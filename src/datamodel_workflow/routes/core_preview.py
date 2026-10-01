"""Authenticated, read-only viewer of the configured snapshot closure."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
from collections.abc import Callable
from typing import Annotated, Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.errors import PyMongoError
from pydantic import TypeAdapter

from ..application_settings import ApplicationSettings
from ..auth import get_current_user
from ..datamodel_snapshots.builder import SnapshotBuildError
from ..datamodel_snapshots.content_cache import SnapshotIntegrityError
from ..datamodel_snapshots.resolver import SnapshotResolver
from ..datamodel_snapshots.source import SnapshotSource, SnapshotSourceError
from datamodel_workflow.core.errors import IntegrityViolation
from .snapshot_responses import CorePreviewResponse
from .error_contracts import domain_errors, server_failure
from ..services.core_preview import (
    CorePreviewNotFound,
    read_core_preview,
)


def create_core_preview_router(
    *,
    settings: ApplicationSettings,
    source_factory: Callable[[], SnapshotSource],
) -> APIRouter:
    router = APIRouter()

    @router.get(
        "/api/datamodel/core-preview",
        response_model=CorePreviewResponse,
        response_model_exclude_unset=True,
    )
    async def get_core_preview(
        project_id: str | None = None,
        module_id: str = Query(default="combined", min_length=1),
        closure_sha256: Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")] = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> CorePreviewResponse:
        if not current_user.get("_id"):
            raise HTTPException(status_code=401, detail="Authentication required.")
        if project_id is not None and project_id != settings.project.project_id:
            raise HTTPException(status_code=403, detail="Project access denied.")
        catalog = settings.snapshot_catalog
        if catalog is None:
            return TypeAdapter(CorePreviewResponse).validate_python(
                {"success": True, "enabled": False}
            )
        try:
            return TypeAdapter(CorePreviewResponse).validate_python(
                await asyncio.to_thread(
                    read_core_preview,
                    catalog=catalog,
                    knowledge=settings.workflow.knowledge,
                    resolver=SnapshotResolver(
                        source_factory(), bounded_executor=run_bounded
                    ),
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
        except requests.RequestException as error:
            raise HTTPException(
                status_code=502,
                detail={
                    "code": "snapshot.source.unavailable",
                    "message": "The ontology source could not be read.",
                },
            ) from error
        except (PyMongoError, TimeoutError) as error:
            raise HTTPException(
                status_code=503, detail="Snapshot source unavailable."
            ) from error
        except Exception:
            with domain_errors():
                raise

    return router
