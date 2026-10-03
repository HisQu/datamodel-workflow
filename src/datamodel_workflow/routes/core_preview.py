"""Authenticated, read-only viewer of the configured snapshot closure."""

from __future__ import annotations


import asyncio
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from ..runtime.io_failures import SOURCE_FAILURES, STORAGE_FAILURES
from pydantic import TypeAdapter

from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from ..knowledge.config import KnowledgeConfig
from ..http_transport.auth_dependencies import get_current_user
from datamodel_workflow.datamodel.snapshots.builder import SnapshotBuildError
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from ..runtime.snapshots import snapshot_resolver
from ..runtime.snapshot_source import SnapshotSource
from datamodel_workflow.datamodel.snapshots.errors import SnapshotSourceError
from datamodel_workflow.core.errors import IntegrityViolation
from ..runtime.snapshot_preview import read_core_preview
from .snapshot_responses import CorePreviewResponse
from datamodel_workflow.http_transport.errors import domain_errors, server_failure
from datamodel_workflow.datamodel.views.rdf import CorePreviewNotFound


def create_core_preview_router(
    *,
    project_id: str,
    catalog: SnapshotCatalog | None,
    knowledge: KnowledgeConfig | None,
    source_factory: Callable[[], SnapshotSource],
) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/api/datamodel/core-preview",
        response_model=CorePreviewResponse,
        response_model_exclude_unset=True,
    )
    async def get_core_preview(
        requested_project: str | None = Query(default=None, alias="project_id"),
        module_id: str = Query(default="combined", min_length=1),
        closure_sha256: Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")] = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> CorePreviewResponse:
        if not current_user.get("_id"):
            raise HTTPException(status_code=401, detail="Authentication required.")
        if requested_project is not None and requested_project != project_id:
            raise HTTPException(status_code=403, detail="Project access denied.")
        if catalog is None:
            return TypeAdapter(CorePreviewResponse).validate_python(
                {"success": True, "enabled": False}
            )
        try:
            return TypeAdapter(CorePreviewResponse).validate_python(
                await asyncio.to_thread(
                    read_core_preview,
                    catalog=catalog,
                    knowledge=knowledge,
                    resolver=snapshot_resolver(source_factory()),
                    module_id=module_id,
                    closure_sha256=closure_sha256,
                )
            )
        except CorePreviewNotFound as error:
            raise HTTPException(
                status_code=404, detail="Requested ontology view was not found."
            ) from error
        except SnapshotBuildError as error:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": error.code,
                    "message": "The configured ontology cannot be displayed.",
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

    return router
