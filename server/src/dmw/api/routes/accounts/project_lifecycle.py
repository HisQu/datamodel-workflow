"""Deleting a project, and the deleted projects administrators restore or purge (F121, built
provisionally).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from typing import Final

from fastapi import APIRouter
from pydantic import Field

from dmw.accounts import Project, ProjectState
from dmw.accounts.domain.values import ProjectName
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.access.bodies import PersonBody
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.permission_history import display_names, person_body
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ProjectBody, ResponseBody
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId

project_deletion_router = APIRouter(prefix="/projects", tags=["projects"])
deleted_projects_router = APIRouter(prefix="/deleted-projects", tags=["projects"])

_TYPED_NAME: Final = problem_response_documentation(
    "`invalid_value`: the typed name is not the project's name."
)
_NOT_FOUND: Final = problem_response_documentation(
    "`resource_not_found`: no such project, or it is deleted already."
)


class TypedProjectNameBody(RequestBody):
    typed_name: str = Field(
        max_length=200,
        description="The project's name, typed once more to confirm (GitHub's pattern).",
    )


class ProjectRenameBody(RequestBody):
    name: str = Field(max_length=200)


@project_deletion_router.put(
    "/{project_id}/name",
    summary="Rename a project (project administrators and administrators)",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: _NOT_FOUND,
        409: problem_response_documentation("`resource_already_exists`: the name is taken."),
    },
)
async def rename_project(
    project_id: str, body: ProjectRenameBody, principal: CurrentPrincipal, accounts: Accounts
) -> ProjectBody:
    project = await accounts.project_lifecycle.rename(
        principal, ProjectId.parse(project_id), ProjectName.parse(body.name)
    )
    return ProjectBody.of(project)


class DeletedProjectBody(ResponseBody):
    id: str
    name: str
    state: ProjectState
    deleted_by: PersonBody
    deleted_at: datetime
    purgeable_from: datetime = Field(
        description="From then on an administrator may purge it; until it is purged, it can "
        "be restored."
    )
    purged_by: PersonBody | None = Field(description="Who started the purge, once someone did.")
    purged_at: datetime | None = Field(description="When the purge finished.")
    purge_available: bool = Field(
        description="False while some module can't purge a project's data yet; a purge then "
        "refuses with `project_purge_unavailable`, and the project stays restorable."
    )


@project_deletion_router.post(
    "/{project_id}/deletion",
    summary="Delete a project; an administrator can restore it until it is purged",
    description=(
        "For project administrators and administrators. The project leaves every list and "
        "nobody may open it; its data stays until an administrator purges it, once the "
        "installation's restore period is over. The installation's own project can't be "
        "deleted."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: _NOT_FOUND,
        409: problem_response_documentation(
            "`illegal_state_transition`: someone deleted it meanwhile."
        ),
        422: _TYPED_NAME,
    },
)
async def delete_project(
    project_id: str, body: TypedProjectNameBody, principal: CurrentPrincipal, accounts: Accounts
) -> DeletedProjectBody:
    project = await accounts.project_lifecycle.delete(
        principal, ProjectId.parse(project_id), typed_name=body.typed_name
    )
    return (await _deleted_bodies(accounts, [project]))[0]


@deleted_projects_router.get(
    "",
    summary="The deleted projects, oldest first, with those being purged and purged ones",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_deleted_projects(
    principal: CurrentPrincipal, accounts: Accounts
) -> list[DeletedProjectBody]:
    return await _deleted_bodies(
        accounts, await accounts.project_lifecycle.deleted_projects(principal)
    )


@deleted_projects_router.post(
    "/{project_id}/restore",
    summary="Restore a deleted project as it was (administrators)",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no such project."),
        409: problem_response_documentation(
            "`illegal_state_transition`: it isn't deleted, or its purge has started."
        ),
    },
)
async def restore_project(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> ProjectBody:
    project = await accounts.project_lifecycle.restore(principal, ProjectId.parse(project_id))
    return ProjectBody.of(project)


@deleted_projects_router.post(
    "/{project_id}/purge",
    summary="Erase a deleted project's data for good (administrators)",
    description=(
        "Once its restore period is over. Each module erases what it holds for the project; "
        "the project's record and its history stay. A purge cut off is finished by asking "
        "again."
    ),
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        404: problem_response_documentation("`resource_not_found`: no such project."),
        409: problem_response_documentation(
            "`project_restore_period_running`: it can still be restored; "
            "`project_purge_unavailable`: some of its data can't be purged yet; "
            "`illegal_state_transition`: it isn't deleted."
        ),
        422: _TYPED_NAME,
    },
)
async def purge_project(
    project_id: str, body: TypedProjectNameBody, principal: CurrentPrincipal, accounts: Accounts
) -> DeletedProjectBody:
    project = await accounts.project_lifecycle.purge(
        principal, ProjectId.parse(project_id), typed_name=body.typed_name
    )
    return (await _deleted_bodies(accounts, [project]))[0]


async def _deleted_bodies(accounts: Accounts, projects: list[Project]) -> list[DeletedProjectBody]:
    people: list[UserId] = []
    for project in projects:
        if project.deletion is not None:
            people.append(project.deletion.deleted_by)
            if project.deletion.purged_by is not None:
                people.append(project.deletion.purged_by)
    names = await display_names(accounts, people)
    available = accounts.project_lifecycle.purge_available
    return [_deleted_body(project, names, purge_available=available) for project in projects]


def _deleted_body(
    project: Project, names: dict[UserId, str], *, purge_available: bool
) -> DeletedProjectBody:
    deletion = project.deletion
    if deletion is None:
        raise DmwError(
            ErrorCode.INTERNAL_ERROR,
            f"The {project.state} project has no deletion record.",
            details={"project_id": str(project.id)},
        )
    return DeletedProjectBody(
        id=str(project.id),
        name=project.name.text,
        state=project.state,
        deleted_by=person_body(deletion.deleted_by, names),
        deleted_at=deletion.deleted_at,
        purgeable_from=deletion.purgeable_from,
        purged_by=None if deletion.purged_by is None else person_body(deletion.purged_by, names),
        purged_at=deletion.purged_at,
        purge_available=purge_available,
    )
