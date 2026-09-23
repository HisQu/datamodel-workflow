"""Authenticated, read-only Core presentation using the configured source manifest."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from ..application_settings import ApplicationSettings
from ..auth import get_current_user
from ..github_io import _get_file_from_ref
from ..projects.context import ActorRef, DatamodelSelector, RunContext
from ..services.core_preview import CorePreviewError, read_core_preview
from ..services.ontology_files import (
    ProjectAccessError,
    SourceFileReader,
    configuration_sha256,
)


def create_core_preview_router(
    *, settings: ApplicationSettings, fetch_file: SourceFileReader = _get_file_from_ref
) -> APIRouter:
    router = APIRouter()
    config_hash = configuration_sha256(settings)

    @router.get("/api/datamodel/core-preview")
    async def get_core_preview(
        project_id: str | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if not current_user.get("_id"):
            raise HTTPException(status_code=401, detail="Authentication required.")
        preview = settings.project.core_preview
        try:
            context = RunContext(
                project_id=project_id if project_id is not None else settings.project.project_id,
                actor=ActorRef(
                    user_id=str(current_user["_id"]),
                    permission_level=current_user.get("permission_level", 0),
                ),
                operation="ontology:read",
                configuration_sha256=config_hash,
                datamodel=DatamodelSelector(
                    ref_type="commit" if preview else "branch",
                    ref_name=preview.commit_sha if preview else settings.project.datamodel_source.default_ref,
                ),
            )
            return await asyncio.to_thread(
                read_core_preview, settings=settings, context=context, fetch_file=fetch_file,
            )
        except ProjectAccessError as error:
            raise HTTPException(status_code=403, detail=str(error)) from error
        except ValidationError as error:
            raise HTTPException(
                status_code=422,
                detail=error.errors(include_url=False, include_context=False),
            ) from error
        except CorePreviewError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error

    return router
