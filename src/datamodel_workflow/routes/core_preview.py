"""Authenticated, read-only viewer of the configured snapshot closure."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Annotated, Any

import requests
from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo.errors import PyMongoError

from ..application_settings import ApplicationSettings
from ..auth import get_current_user
from ..datamodel_snapshots.builder import SnapshotBuildError
from ..datamodel_snapshots.content_cache import SnapshotIntegrityError
from ..datamodel_snapshots.resolver import SnapshotResolver
from ..datamodel_snapshots.source import SnapshotSource, SnapshotSourceError
from ..services.core_preview import (
    CorePreviewError, CorePreviewNotFound, read_core_preview,
)


def create_core_preview_router(
    *, settings: ApplicationSettings, source_factory: Callable[[], SnapshotSource],
) -> APIRouter:
    router = APIRouter()

    @router.get("/api/datamodel/core-preview")
    async def get_core_preview(
        project_id: str | None = None,
        module_id: str = Query(default="combined", min_length=1),
        closure_sha256: Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")] = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if not current_user.get("_id"):
            raise HTTPException(status_code=401, detail="Authentication required.")
        if project_id is not None and project_id != settings.project.project_id:
            raise HTTPException(status_code=403, detail="Project access denied.")
        catalog = settings.snapshot_catalog
        if catalog is None:
            return {"success": True, "enabled": False}
        try:
            return await asyncio.to_thread(
                read_core_preview, catalog=catalog,
                knowledge=settings.workflow.knowledge,
                resolver=SnapshotResolver(source_factory()),
                module_id=module_id, closure_sha256=closure_sha256,
            )
        except CorePreviewNotFound as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except (CorePreviewError, SnapshotBuildError) as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except (SnapshotIntegrityError, SnapshotSourceError,
                requests.RequestException) as error:
            raise HTTPException(status_code=502, detail=str(error)) from error
        except (PyMongoError, RuntimeError) as error:
            raise HTTPException(status_code=503, detail="Snapshot source unavailable.") from error

    return router
