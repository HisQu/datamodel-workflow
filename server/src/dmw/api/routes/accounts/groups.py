"""Permission groups (F18, built provisionally, awaiting acceptance): installation groups
for administrators, a project's own groups, and the roles and curation a project gives
groups (F133).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Final, Self

from fastapi import APIRouter
from pydantic import Field

from dmw.accounts import (
    Group,
    GroupId,
    GroupName,
    GroupView,
    ItemKindName,
    ProjectGroup,
    ProjectRole,
    User,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.ids import ProjectId, UserId

groups_router = APIRouter(tags=["projects"])

_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: group, project or account."),
    409: problem_response_documentation(
        "`resource_already_exists`: a group of that name here, or the person in it already."
    ),
}


class GroupPersonBody(ResponseBody):
    user_id: str
    display_name: str

    @classmethod
    def of(cls, user: User) -> Self:
        return cls(user_id=str(user.id), display_name=str(user.display_name))


class GroupBody(ResponseBody):
    group_id: str
    name: str
    project_id: str | None = Field(
        description="The project of a project group; None for an installation group."
    )
    parent_id: str | None = Field(description="The installation group it sits in.")

    @classmethod
    def of(cls, group: Group) -> Self:
        return cls(
            group_id=str(group.id),
            name=group.name.text,
            project_id=None if group.project_id is None else str(group.project_id),
            parent_id=None if group.parent_id is None else str(group.parent_id),
        )


class GroupWithMembersBody(GroupBody):
    members: list[GroupPersonBody]

    @classmethod
    def of_view(cls, view: GroupView) -> Self:
        return cls(
            **GroupBody.of(view.group).model_dump(),
            members=[GroupPersonBody.of(user) for user in view.members],
        )


class ProjectGroupBody(GroupBody):
    role: ProjectRole | None = Field(
        description="None: a group that holds no role here, its own or one that only curates."
    )
    curated_kinds: list[str] = Field(description="The item kinds the group curates here.")
    members: list[GroupPersonBody] = Field(description="The people put into the group themselves.")
    people_reached: list[GroupPersonBody] = Field(
        description="Everyone the role and curation reach: the members and those of the groups "
        "inside it."
    )

    @classmethod
    def of_project_group(cls, entry: ProjectGroup) -> Self:
        return cls(
            **GroupBody.of(entry.group).model_dump(),
            role=entry.role,
            curated_kinds=sorted(kind.name for kind in entry.curated_kinds),
            members=[GroupPersonBody.of(user) for user in entry.members],
            people_reached=[GroupPersonBody.of(user) for user in entry.people_reached],
        )


class GroupCreationBody(RequestBody):
    name: str
    parent_id: str | None = None


class GroupChangeBody(RequestBody):
    name: str
    parent_id: str | None


class GroupMemberBody(RequestBody):
    user_id: str


class GroupRoleBody(RequestBody):
    role: ProjectRole


class GroupCurationBody(RequestBody):
    kinds: list[str] = Field(description="Every item kind the group curates; none takes it.")


def _group_id(text: str | None) -> GroupId | None:
    return None if text is None else GroupId.parse(text)


@groups_router.get(
    "/accounts/groups",
    summary="The installation's groups with their members (administrators)",
    responses=_RESPONSES,
)
async def list_installation_groups(
    principal: CurrentPrincipal, accounts: Accounts
) -> list[GroupWithMembersBody]:
    views = await accounts.groups.installation_groups(principal)
    return [GroupWithMembersBody.of_view(view) for view in views]


@groups_router.post(
    "/accounts/groups",
    summary="Create an installation group, at the top or inside another (administrators)",
    status_code=HTTPStatus.CREATED,
    responses=_RESPONSES,
)
async def create_installation_group(
    body: GroupCreationBody, principal: CurrentPrincipal, accounts: Accounts
) -> GroupBody:
    group = await accounts.groups.create(
        principal, GroupName.parse(body.name), project_id=None, parent_id=_group_id(body.parent_id)
    )
    return GroupBody.of(group)


@groups_router.put(
    "/accounts/groups/{group_id}",
    summary="Rename a group, or move an installation group",
    responses=_RESPONSES,
)
async def change_group(
    group_id: str, body: GroupChangeBody, principal: CurrentPrincipal, accounts: Accounts
) -> GroupBody:
    group = await accounts.groups.change(
        principal,
        GroupId.parse(group_id),
        name=GroupName.parse(body.name),
        parent_id=_group_id(body.parent_id),
    )
    return GroupBody.of(group)


@groups_router.delete(
    "/accounts/groups/{group_id}",
    summary="Remove a group, its members and the roles projects give it",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def delete_group(group_id: str, principal: CurrentPrincipal, accounts: Accounts) -> None:
    await accounts.groups.delete(principal, GroupId.parse(group_id))


@groups_router.post(
    "/accounts/groups/{group_id}/members",
    summary="Put a person into a group",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def add_group_member(
    group_id: str, body: GroupMemberBody, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.groups.add_member(principal, GroupId.parse(group_id), UserId.parse(body.user_id))


@groups_router.delete(
    "/accounts/groups/{group_id}/members/{user_id}",
    summary="Take a person out of a group",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def remove_group_member(
    group_id: str, user_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.groups.remove_member(principal, GroupId.parse(group_id), UserId.parse(user_id))


@groups_router.get(
    "/projects/{project_id}/groups",
    summary="The groups the project gives a role, and its own groups",
    responses=_RESPONSES,
)
async def list_project_groups(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> list[ProjectGroupBody]:
    entries = await accounts.groups.project_groups(principal, ProjectId.parse(project_id))
    return [ProjectGroupBody.of_project_group(entry) for entry in entries]


@groups_router.post(
    "/projects/{project_id}/groups",
    summary="Create one of the project's own groups",
    status_code=HTTPStatus.CREATED,
    responses=_RESPONSES,
)
async def create_project_group(
    project_id: str, body: GroupCreationBody, principal: CurrentPrincipal, accounts: Accounts
) -> GroupBody:
    group = await accounts.groups.create(
        principal,
        GroupName.parse(body.name),
        project_id=ProjectId.parse(project_id),
        parent_id=_group_id(body.parent_id),
    )
    return GroupBody.of(group)


@groups_router.get(
    "/projects/{project_id}/grantable-groups",
    summary="The groups the project could give a role (for those who manage members)",
    responses=_RESPONSES,
)
async def list_grantable_groups(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> list[GroupBody]:
    groups = await accounts.groups.grantable(principal, ProjectId.parse(project_id))
    return [GroupBody.of(group) for group in groups]


@groups_router.put(
    "/projects/{project_id}/groups/{group_id}/role",
    summary="Give a group a role in the project, or change it",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def give_group_role(
    project_id: str,
    group_id: str,
    body: GroupRoleBody,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> None:
    await accounts.groups.give_role(
        principal, ProjectId.parse(project_id), GroupId.parse(group_id), body.role
    )


@groups_router.delete(
    "/projects/{project_id}/groups/{group_id}/role",
    summary="Take a group's role in the project away",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def take_group_role(
    project_id: str, group_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.groups.take_role(principal, ProjectId.parse(project_id), GroupId.parse(group_id))


@groups_router.put(
    "/projects/{project_id}/groups/{group_id}/curation",
    summary="Set the item kinds a group curates in the project (those who manage curators)",
    status_code=HTTPStatus.NO_CONTENT,
    responses={
        **_RESPONSES,
        422: problem_response_documentation(
            "`invalid_value`: an item kind's format, a project's group elsewhere, or no change."
        ),
    },
)
async def set_group_curation(
    project_id: str,
    group_id: str,
    body: GroupCurationBody,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> None:
    await accounts.groups.set_curation(
        principal,
        ProjectId.parse(project_id),
        GroupId.parse(group_id),
        frozenset(ItemKindName(kind) for kind in body.kinds),
    )
