"""Authenticated links and safe checks for explicitly installed projects."""

from collections.abc import Awaitable, Callable, Mapping
from typing import Annotated, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from ..core.scopes import ThreadScope
from ..export.researchspace import (
    ConnectionCheck,
    EntityLink,
    ResearchSpaceError,
    ResearchSpaceReader,
    check_connection,
    resolve_entity_link,
)
from ..export.service import ExportService
from ..http_transport.auth_dependencies import get_authorized_user
from ..http_transport.errors import domain_errors
from ..projects.config import ProjectConfig


def create_researchspace_router(
    *,
    projects: Mapping[str, ProjectConfig],
    exports: Callable[[str], Awaitable[ExportService]],
    reader: ResearchSpaceReader | None = None,
) -> APIRouter:
    router = APIRouter(
        prefix="/api/projects/{project_id}/researchspace", tags=["ResearchSpace"]
    )

    def scoped_project(
        project_id: str, user: Annotated[dict[str, Any], Depends(get_authorized_user)]
    ) -> ThreadScope:
        project = projects.get(project_id)
        if project is None or project.project_id != project_id:
            raise HTTPException(
                404,
                detail={
                    "code": "researchspace.project_not_found",
                    "message": "Project not found.",
                },
            )
        owner_id = str(user.get("_id") or "")
        if not owner_id or not project.corpus_policy.allows_read(owner_id):
            raise HTTPException(
                403,
                detail={
                    "code": "researchspace.read_denied",
                    "message": "Project read access denied.",
                },
            )
        return ThreadScope(project_id=project_id, owner_id=owner_id)

    def map_error(error: Exception) -> HTTPException | None:
        if isinstance(error, ResearchSpaceError):
            return HTTPException(
                error.status,
                detail={"code": error.code, "message": error.public_message},
            )
        return None

    @router.get("/connection", response_model=ConnectionCheck)
    async def connection(
        scope: Annotated[ThreadScope, Depends(scoped_project)],
    ) -> ConnectionCheck:
        with domain_errors():
            return await check_connection(
                scope, projects[scope.project_id].researchspace, reader
            )

    @router.get("/entity-link", response_model=EntityLink)
    async def entity_link(
        scope: Annotated[ThreadScope, Depends(scoped_project)],
        operation_id: Annotated[str, Query(min_length=1, max_length=160)],
        entity_iri: Annotated[str, Query(min_length=1, max_length=4096)],
    ) -> EntityLink:
        with domain_errors(map_error):
            config = projects[scope.project_id].researchspace
            if config is None or reader is None:
                raise ResearchSpaceError(
                    "researchspace.unavailable",
                    "ResearchSpace is not configured or available.",
                    503,
                )
            return await resolve_entity_link(
                scope,
                operation_id,
                entity_iri,
                config,
                reader,
                await exports(scope.project_id),
            )

    return router
