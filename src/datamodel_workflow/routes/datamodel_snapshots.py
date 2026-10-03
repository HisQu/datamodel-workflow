"""Authenticated reads of configured current and historical import closures."""

from __future__ import annotations


import asyncio
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path
from ..runtime.io_failures import SOURCE_FAILURES, STORAGE_FAILURES

from ..http_transport.auth_dependencies import get_current_user
from datamodel_workflow.datamodel.snapshots.builder import SnapshotBuildError
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from ..runtime.snapshot_source import SnapshotSource
from datamodel_workflow.datamodel.snapshots.errors import SnapshotSourceError
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolution
from ..runtime.snapshots import snapshot_resolver
from datamodel_workflow.core.errors import IntegrityViolation
from .snapshot_responses import SnapshotView
from datamodel_workflow.http_transport.errors import domain_errors, server_failure


def current_snapshot_response(result: SnapshotResolution) -> dict[str, Any]:
    """Project freshness and closure warnings from the resolved immutable snapshot."""
    warnings: list[str] = []
    if result.freshness == "stale":
        warnings.append("GitHub was unavailable; this is a stale immutable read.")
    linked = result.build.manifest.linked_data
    if linked is not None:
        missing = sum(item.status != "resolved" for item in linked.resolutions)
        if missing:
            warnings.append(
                f"{missing} external references remain unresolved; see manifest resolution details."
            )
    if any(ref.ref_moved for ref in result.refs):
        warnings.append(
            "A configured release tag moved from its first observed commit."
        )
    return {
        "closure_sha256": result.closure_sha256,
        "manifest": result.build.manifest,
        "freshness": result.freshness,
        "warnings": warnings,
    }


def _checked_catalog(
    catalog: SnapshotCatalog | None,
    configured_project: str,
    requested_project: str | None,
    user: dict[str, Any],
) -> SnapshotCatalog:
    if not user.get("_id"):
        raise HTTPException(status_code=401, detail="Authentication required.")
    if requested_project is not None and requested_project != configured_project:
        raise HTTPException(status_code=403, detail="Project access denied.")
    if catalog is None:
        raise HTTPException(
            status_code=409, detail="Snapshot catalog is not configured."
        )
    return catalog


def create_snapshot_router(
    *,
    catalog: SnapshotCatalog | None,
    project_id: str,
    source_factory: Callable[[], SnapshotSource],
) -> APIRouter:
    router = APIRouter()
    project_id_configured = project_id

    @router.get(
        "/api/datamodel/snapshots/current",
        response_model=SnapshotView,
        response_model_exclude_unset=True,
    )
    async def current_snapshot(
        project_id: str | None = None,
        allow_stale: bool = False,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> SnapshotView:
        selected = _checked_catalog(
            catalog, project_id_configured, project_id, current_user
        )
        try:
            result = await asyncio.to_thread(
                snapshot_resolver(source_factory()).resolve,
                root_module_ids=selected.root_module_ids,
                modules=selected.modules,
                import_map=selected.import_map,
                linked_data_policy=selected.linked_data,
                allow_stale=allow_stale,
            )
        except SnapshotBuildError as error:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": error.code,
                    "message": "The configured ontology modules cannot form a valid snapshot.",
                },
            ) from error
        except SnapshotIntegrityError as error:
            raise server_failure(
                IntegrityViolation("Snapshot cache integrity check failed."),
                cause=error,
            ) from error
        except SnapshotSourceError as error:
            raise HTTPException(
                status_code=502,
                detail={
                    "code": error.code,
                    "message": "The ontology source could not be read.",
                },
            ) from error
        except SOURCE_FAILURES as error:
            raise HTTPException(
                status_code=502,
                detail={
                    "code": "snapshot.source.unavailable",
                    "message": "The ontology source could not be read.",
                },
            ) from error
        except STORAGE_FAILURES as error:
            raise HTTPException(
                status_code=503, detail="Snapshot source unavailable."
            ) from error
        except Exception:
            with domain_errors():
                raise
        return SnapshotView.model_validate(current_snapshot_response(result))

    @router.get(
        "/api/datamodel/snapshots/{closure_sha256}",
        response_model=SnapshotView,
        response_model_exclude_unset=True,
    )
    async def historical_snapshot(
        closure_sha256: Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")],
        project_id: str | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> SnapshotView:
        selected = _checked_catalog(
            catalog, project_id_configured, project_id, current_user
        )
        try:
            resolver = snapshot_resolver(source_factory())
            manifest = await asyncio.to_thread(
                resolver.cache.get_manifest, closure_sha256
            )
            if manifest is None or not selected.allows_manifest(manifest):
                raise HTTPException(
                    status_code=404, detail="Snapshot not found for project."
                )
            build = await asyncio.to_thread(resolver.load, closure_sha256)
        except HTTPException:
            raise
        except (SnapshotBuildError, SnapshotIntegrityError) as error:
            raise server_failure(
                IntegrityViolation("Historical snapshot integrity check failed."),
                cause=error,
            ) from error
        except STORAGE_FAILURES as error:
            raise HTTPException(
                status_code=503, detail="Snapshot cache unavailable."
            ) from error
        except Exception:
            with domain_errors():
                raise
        if build is None:
            raise HTTPException(
                status_code=404, detail="Snapshot not found for project."
            )
        return SnapshotView.model_validate(
            {
                "closure_sha256": build.closure_sha256,
                "manifest": build.manifest,
                "freshness": "historical",
                "warnings": [
                    "This pinned snapshot does not verify the current Git ref."
                ],
            }
        )

    return router
