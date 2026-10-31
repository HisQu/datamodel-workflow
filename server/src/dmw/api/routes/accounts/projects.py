"""Projects, their members and their curators.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus

from fastapi import APIRouter, Request

from dmw.accounts import CuratorAssignmentId
from dmw.api.dmw_library import (
    installed_dmw_library,
    project_basis,
    start_new_project,
    start_with_own_content,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import resources_of, workspace_notifier_of
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
    client_address,
)
from dmw.api.routes.accounts.requests import (
    CuratorAssignmentBody,
    MemberAdditionBody,
    MemberRoleBody,
    MemberSuggestionQueryBody,
    ProjectCreationBody,
)
from dmw.api.routes.accounts.responses import (
    AccountSuggestionBody,
    DmwLibraryBody,
    PersonAccessBody,
    ProjectBody,
    ProjectMemberBody,
    ProjectOverviewBody,
    ProjectStartBody,
)
from dmw.api.routes.accounts.responses import (
    CuratorAssignmentBody as CuratorAssignmentResponseBody,
)
from dmw.kernel.ids import ProjectId, UserId

projects_router = APIRouter(prefix="/projects", tags=["projects"])
dmw_library_router = APIRouter(prefix="/dmw-library", tags=["projects"])

_PROJECT_RESPONSES: dict[int | str, dict[str, object]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: project, account or member."),
}
_CHANGING_RESPONSES: dict[int | str, dict[str, object]] = {
    **_PROJECT_RESPONSES,
    409: problem_response_documentation(
        "`resource_already_exists`, or `last_project_administrator`."
    ),
}


@projects_router.post(
    "",
    summary="Create a project with its workspace; its creator becomes its project administrator",
    status_code=HTTPStatus.CREATED,
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        403: problem_response_documentation(
            "`project_creation_not_allowed`: the installation lets only administrators "
            "create projects; or `csrf_token_invalid` for a cookie session."
        ),
        409: problem_response_documentation(
            "`project_limit_reached`: the member has created as many projects as the "
            "installation allows."
        ),
    },
)
async def create_project(
    body: ProjectCreationBody, request: Request, principal: CurrentPrincipal, accounts: Accounts
) -> ProjectBody:
    project = await accounts.projects.create(
        principal, body.project_name(), starts_with_dmw_library=body.start_with_dmw_library
    )
    await workspace_notifier_of(request).project_created(project.id, principal.user_id)
    if project.starts_with_dmw_library:
        await start_new_project(resources_of(request), project.id, principal.user_id)
    return ProjectBody.of(project)


@projects_router.get(
    "",
    summary="The projects the caller can see, each with the DMW basis it inherits",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_projects(
    request: Request, principal: CurrentPrincipal, accounts: Accounts
) -> list[ProjectBody]:
    resources = resources_of(request)
    return [
        ProjectBody.of(project, await project_basis(resources, project.id))
        for project in await accounts.projects.list_visible(principal)
    ]


@projects_router.get(
    "/{project_id}",
    summary="A project and what the caller may do in it",
    responses=_PROJECT_RESPONSES,
)
async def read_project(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> ProjectOverviewBody:
    overview = await accounts.projects.get(principal, ProjectId.parse(project_id))
    return ProjectOverviewBody.of(overview)


@projects_router.post(
    "/{project_id}/start",
    summary="Start a project whose content its creator loaded, such as a seed's",
    description=(
        "For a project made with `start_with_dmw_library` false, once its own content, "
        "whose bindings pin the DMW library, is loaded: it starts at its latest version, "
        "where its versions begin at 1.0.0, and from then on it is offered the DMW "
        "library's newer versions (ADR-0037). A project that has started keeps its start; "
        "one the server started with the library answers it. For project administrators."
    ),
    responses={
        **_PROJECT_RESPONSES,
        409: problem_response_documentation(
            "`illegal_state_transition`: the project starts with the DMW library, and the "
            "server has not started it yet."
        ),
    },
)
async def start_project(
    project_id: str, request: Request, principal: CurrentPrincipal
) -> ProjectStartBody:
    started = await start_with_own_content(
        resources_of(request), principal, ProjectId.parse(project_id)
    )
    return ProjectStartBody(started_at=str(started))


@dmw_library_router.get(
    "",
    summary="This start's DMW library load and its outcome",
    description=(
        "The DMW project once the server's start has installed the library this release "
        "ships, which new projects and seeds pin; `project_id` is null while loading or "
        "after failure (ADR-0037). A seed waits while loading and stops with the reason "
        "on failure. Installed is terminal, before the reconciliation of other projects."
    ),
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_dmw_library(request: Request, _principal: CurrentPrincipal) -> DmwLibraryBody:
    resources = resources_of(request)
    installed = installed_dmw_library(resources)
    published = resources.dmw_library
    return DmwLibraryBody(
        project_id=None if installed is None else str(installed),
        state="loading" if published is None else published.state,
        reason=None if published is None else published.reason,
    )


@projects_router.get(
    "/{project_id}/members", summary="The project's members", responses=_PROJECT_RESPONSES
)
async def list_members(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> list[ProjectMemberBody]:
    members = await accounts.members.list_members(principal, ProjectId.parse(project_id))
    return [ProjectMemberBody.of(member) for member in members]


@projects_router.post(
    "/{project_id}/members",
    summary="Add an existing account as a member",
    status_code=HTTPStatus.CREATED,
    responses=_CHANGING_RESPONSES,
)
async def add_member(
    project_id: str, body: MemberAdditionBody, principal: CurrentPrincipal, accounts: Accounts
) -> ProjectMemberBody:
    member = await accounts.members.add(
        principal, ProjectId.parse(project_id), user_id=UserId.parse(body.user_id), role=body.role
    )
    return ProjectMemberBody.of(member)


@projects_router.post(
    "/{project_id}/member-suggestions",
    summary="Accounts to add, matching what was typed (for those who may manage members)",
    description=(
        "Active accounts that are not members yet, whose name has a word starting with the "
        "query or whose email is the whole query. Each carries only its name and a masked "
        "email. A query under three characters suggests nobody."
    ),
    responses={
        **_PROJECT_RESPONSES,
        429: problem_response_documentation("`rate_limited`: wait and try again."),
    },
)
async def suggest_members(
    project_id: str,
    body: MemberSuggestionQueryBody,
    request: Request,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> list[AccountSuggestionBody]:
    suggestions = await accounts.members.suggest(
        principal, ProjectId.parse(project_id), body.query, client_address(request)
    )
    return [AccountSuggestionBody.of(suggestion) for suggestion in suggestions]


@projects_router.put(
    "/{project_id}/members/{user_id}",
    summary="Change a member's role",
    responses=_CHANGING_RESPONSES,
)
async def change_member_role(
    project_id: str,
    user_id: str,
    body: MemberRoleBody,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> ProjectMemberBody:
    member = await accounts.members.change_role(
        principal, ProjectId.parse(project_id), UserId.parse(user_id), body.role
    )
    return ProjectMemberBody.of(member)


@projects_router.delete(
    "/{project_id}/members/{user_id}",
    summary="Remove a member and their curator assignments",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_CHANGING_RESPONSES,
)
async def remove_member(
    project_id: str, user_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.members.remove(principal, ProjectId.parse(project_id), UserId.parse(user_id))


@projects_router.get(
    "/{project_id}/access",
    summary="Everyone with a role here, where it comes from, and what each may do (F133)",
    responses=_PROJECT_RESPONSES,
)
async def list_people_with_access(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> list[PersonAccessBody]:
    people = await accounts.members.people_with_access(principal, ProjectId.parse(project_id))
    return [PersonAccessBody.of(person) for person in people]


@projects_router.get(
    "/{project_id}/curators",
    summary="Who curates which kind of item, or which item",
    responses=_PROJECT_RESPONSES,
)
async def list_curators(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> list[CuratorAssignmentResponseBody]:
    assignments = await accounts.curators.list_assignments(principal, ProjectId.parse(project_id))
    return [CuratorAssignmentResponseBody.of(assignment) for assignment in assignments]


@projects_router.post(
    "/{project_id}/curators",
    summary="Make a member a curator of an item kind, or of one item",
    status_code=HTTPStatus.CREATED,
    responses=_CHANGING_RESPONSES,
)
async def assign_curator(
    project_id: str, body: CuratorAssignmentBody, principal: CurrentPrincipal, accounts: Accounts
) -> CuratorAssignmentResponseBody:
    assignment = await accounts.curators.assign(
        principal, ProjectId.parse(project_id), UserId.parse(body.user_id), body.scope()
    )
    return CuratorAssignmentResponseBody.of(assignment)


@projects_router.delete(
    "/{project_id}/curators/{assignment_id}",
    summary="Remove a curator assignment",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_PROJECT_RESPONSES,
)
async def remove_curator(
    project_id: str, assignment_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.curators.remove(
        principal, ProjectId.parse(project_id), CuratorAssignmentId.parse(assignment_id)
    )
