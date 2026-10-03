"""Authenticated personal workspace preferences, separate from workflow definitions."""

from collections.abc import Awaitable, Callable
from fastapi import APIRouter, Depends

from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.http_transport.errors import domain_errors, map_pipeline_error
from datamodel_workflow.projects.user_preferences import (
    UserPreferencesService,
    UserWorkspaceRevision,
    WorkspaceSave,
)
from datamodel_workflow.projects.user_preferences import UserWorkspacePreferences
from pydantic import Field
from .thread_contracts import RequestModel, thread_scope_dependency


class SaveWorkspaceRequest(RequestModel):
    expected_revision: int = Field(ge=0)
    operation_id: str = Field(min_length=1)
    preferences: UserWorkspacePreferences


def create_user_preferences_router(
    *,
    project_id: str,
    service_factory: Callable[[], Awaitable[UserPreferencesService]],
    corpus_policy: Callable[[str], Awaitable[bool]] | None = None,
) -> APIRouter:
    router = APIRouter(
        prefix="/api/projects/{project_id}/preferences", tags=["workspace preferences"]
    )
    authenticated_scope = thread_scope_dependency(
        project_id=project_id, corpus_policy=corpus_policy
    )
    installed_project = project_id

    async def scope(
        project_id: str, owner: ThreadScope = Depends(authenticated_scope)
    ) -> ThreadScope:
        if project_id != installed_project:
            with domain_errors(map_pipeline_error):
                raise ResourceNotFound("Project is not installed")
        return owner

    @router.get("", response_model=UserWorkspaceRevision)
    async def read(owner: ThreadScope = Depends(scope)) -> UserWorkspaceRevision:
        with domain_errors(map_pipeline_error):
            return await (await service_factory()).read(owner)

    @router.put("", response_model=UserWorkspaceRevision)
    async def save(
        body: SaveWorkspaceRequest, owner: ThreadScope = Depends(scope)
    ) -> UserWorkspaceRevision:
        with domain_errors(map_pipeline_error):
            command = WorkspaceSave.model_validate_json(body.model_dump_json())
            return await (await service_factory()).save(owner, command)

    return router
