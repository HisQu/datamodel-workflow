"""Neutral project publication branch catalogue and explicit registration."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from datamodel_workflow.datamodel.sources.branches import (
    BranchRegistration,
    CreateProjectBranch,
    ImportProjectBranch,
    ProjectBranchView,
)
from datamodel_workflow.http_transport.errors import domain_errors
from datamodel_workflow.runtime.project_branches import ProjectBranches


def create_project_branches_router(
    *,
    service_factory: Callable[[], Awaitable[ProjectBranches]],
    authenticated: Callable[..., Any],
) -> APIRouter:
    router = APIRouter(
        prefix="/api/projects/{project_id}/branches", tags=["Project branches"]
    )
    User = Annotated[dict[str, Any], Depends(authenticated)]

    @router.get("", response_model=tuple[ProjectBranchView, ...])
    async def list_branches(
        project_id: str,
        user: User,
        after: str = Query("", max_length=200),
        limit: int = Query(50, ge=1, le=100),
    ) -> tuple[ProjectBranchView, ...]:
        with domain_errors():
            service = await service_factory()
            return await service.list(
                project_id, str(user["_id"]), after=after, limit=limit
            )

    @router.post("", response_model=BranchRegistration)
    async def create_branch(
        project_id: str, body: CreateProjectBranch, user: User
    ) -> BranchRegistration:
        with domain_errors():
            service = await service_factory()
            return await service.register(project_id, str(user["_id"]), body)

    @router.post("/import", response_model=BranchRegistration)
    async def import_branch(
        project_id: str, body: ImportProjectBranch, user: User
    ) -> BranchRegistration:
        with domain_errors():
            service = await service_factory()
            return await service.register(project_id, str(user["_id"]), body)

    return router
