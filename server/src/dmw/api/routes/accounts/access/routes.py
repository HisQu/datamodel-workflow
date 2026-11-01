"""Groups as permission sets (permissions revision 3, accepted by Johannes on 1 Nov 2026):
each scope's ordered list, a person's access panel, and every change of groups.

A group is one resource whatever its scope (`/accounts/groups/{group_id}`); a list belongs to
the installation (`/accounts/groups`) or a project (`/projects/{project_id}/access`).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Final

from fastapi import APIRouter, Request

from dmw.accounts import GroupId, GroupName, ItemKindName
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.access.bodies import (
    AccessListBody,
    AccessPersonBody,
    CreatedGroupBody,
    GroupChangeBody,
    GroupCreationBody,
    GroupGrantsBody,
    GroupMemberBody,
    GroupOrderBody,
    GroupOrderResultBody,
    InclusionBody,
    PersonPanelBody,
    StarterGroupBody,
)
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
    client_address,
)
from dmw.api.routes.accounts.requests import MemberSuggestionQueryBody
from dmw.api.routes.accounts.responses import AccountSuggestionBody
from dmw.kernel.ids import ItemId, ProjectId, UserId

access_router = APIRouter(tags=["projects"])

_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: group, project or account."),
    409: problem_response_documentation(
        "`resource_already_exists`: a group of that name here, or the person in it already; "
        "`group_order_conflict`: the list changed meanwhile; `last_administrator`, "
        "`last_project_administrator`: the group needs another active member first."
    ),
    422: problem_response_documentation(
        "`invalid_value`: a permission the scope can't hold, a fixed grant, a missing reason for "
        "the server's keys, a nesting or an order that breaks the rules."
    ),
}


def _group_id(text: str | None) -> GroupId | None:
    return None if text is None else GroupId.parse(text)


# ------------------------------------------------------------------ the lists


@access_router.get(
    "/accounts/groups",
    summary="The installation's groups, first on top, with what each allows and whom it reaches",
    responses=_RESPONSES,
)
async def read_installation_access(
    principal: CurrentPrincipal, accounts: Accounts
) -> AccessListBody:
    return AccessListBody.of(await accounts.access_lists.installation_list(principal))


@access_router.get(
    "/accounts/starter-groups",
    summary="The groups every new project starts with, and what each allows",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def read_starter_groups(
    principal: CurrentPrincipal, accounts: Accounts
) -> list[StarterGroupBody]:
    del principal  # anyone signed in: it is the same for everyone
    return [StarterGroupBody.of(starter) for starter in accounts.access_lists.starter_groups()]


@access_router.get(
    "/projects/{project_id}/access",
    summary="The project's groups, first on top, and its people (anyone who reads it)",
    responses=_RESPONSES,
)
async def read_project_access(
    project_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> AccessListBody:
    view = await accounts.access_lists.project_list(principal, ProjectId.parse(project_id))
    return AccessListBody.of(view)


@access_router.get(
    "/projects/{project_id}/access/people/{user_id}",
    summary="One person's access here: each permission, and what gives it or would",
    responses=_RESPONSES,
)
async def read_person_access(
    project_id: str, user_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> PersonPanelBody:
    view = await accounts.access_lists.person_panel(
        principal, ProjectId.parse(project_id), UserId.parse(user_id)
    )
    return PersonPanelBody.of(view)


@access_router.get(
    "/projects/{project_id}/reviewers",
    summary="Who may review changes to one item now (anyone who reads the project)",
    responses=_RESPONSES,
)
async def read_item_reviewers(
    project_id: str,
    *,
    item_kind: str,
    item_id: str,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> list[AccessPersonBody]:
    people = await accounts.access_lists.reviewers(
        principal, ProjectId.parse(project_id), ItemKindName(item_kind), ItemId.parse(item_id)
    )
    return [AccessPersonBody.of(user) for user in people]


@access_router.put(
    "/accounts/groups/order",
    summary="Reorder the installation's groups; only groups below your highest move",
    responses=_RESPONSES,
)
async def reorder_installation_groups(
    body: GroupOrderBody, principal: CurrentPrincipal, accounts: Accounts
) -> GroupOrderResultBody:
    revision = await accounts.group_lists.reorder(
        principal, None, (GroupId.parse(text) for text in body.group_ids), revision=body.revision
    )
    return GroupOrderResultBody(revision=revision)


@access_router.put(
    "/projects/{project_id}/access/order",
    summary="Reorder the project's groups; only groups below your highest move",
    responses=_RESPONSES,
)
async def reorder_project_groups(
    project_id: str, body: GroupOrderBody, principal: CurrentPrincipal, accounts: Accounts
) -> GroupOrderResultBody:
    revision = await accounts.group_lists.reorder(
        principal,
        ProjectId.parse(project_id),
        (GroupId.parse(text) for text in body.group_ids),
        revision=body.revision,
    )
    return GroupOrderResultBody(revision=revision)


@access_router.put(
    "/projects/{project_id}/access/included/{group_id}",
    summary="Include an installation group here, or change what it switches on or off here",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def include_group(
    project_id: str,
    group_id: str,
    body: InclusionBody,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> None:
    await accounts.group_lists.include(
        principal,
        ProjectId.parse(project_id),
        GroupId.parse(group_id),
        {choice.grant(): choice.override for choice in body.overrides},
        reason=body.reason,
    )


@access_router.delete(
    "/projects/{project_id}/access/included/{group_id}",
    summary="Stop including an installation group here",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def exclude_group(
    project_id: str, group_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.group_lists.exclude(
        principal, ProjectId.parse(project_id), GroupId.parse(group_id)
    )


# ----------------------------------------------------------------- the groups


@access_router.post(
    "/accounts/groups",
    summary="Make an installation group, at the bottom of the list or inside another",
    status_code=HTTPStatus.CREATED,
    responses=_RESPONSES,
)
async def create_installation_group(
    body: GroupCreationBody, principal: CurrentPrincipal, accounts: Accounts
) -> CreatedGroupBody:
    group = await accounts.groups.create(
        principal,
        GroupName.parse(body.name),
        project_id=None,
        parent_id=_group_id(body.parent_id),
        grants=frozenset(choice.grant() for choice in body.grants),
    )
    return CreatedGroupBody(group_id=str(group.id), name=group.name.text)


@access_router.post(
    "/projects/{project_id}/groups",
    summary="Make one of the project's own groups, at the bottom of its list",
    status_code=HTTPStatus.CREATED,
    responses=_RESPONSES,
)
async def create_project_group(
    project_id: str, body: GroupCreationBody, principal: CurrentPrincipal, accounts: Accounts
) -> CreatedGroupBody:
    group = await accounts.groups.create(
        principal,
        GroupName.parse(body.name),
        project_id=ProjectId.parse(project_id),
        parent_id=_group_id(body.parent_id),
        grants=frozenset(choice.grant() for choice in body.grants),
    )
    return CreatedGroupBody(group_id=str(group.id), name=group.name.text)


@access_router.put(
    "/accounts/groups/{group_id}",
    summary="Rename a group, or move an installation group into another or to the top",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def change_group(
    group_id: str, body: GroupChangeBody, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.groups.change(
        principal,
        GroupId.parse(group_id),
        name=GroupName.parse(body.name),
        parent_id=_group_id(body.parent_id),
    )


@access_router.put(
    "/accounts/groups/{group_id}/grants",
    summary="Set what a group allows; the server's keys need a reason",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def set_group_grants(
    group_id: str, body: GroupGrantsBody, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.groups.set_grants(
        principal,
        GroupId.parse(group_id),
        frozenset(choice.grant() for choice in body.grants),
        reason=body.reason,
    )


@access_router.delete(
    "/accounts/groups/{group_id}",
    summary="Remove a group, its members and every project's inclusion of it",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def delete_group(group_id: str, principal: CurrentPrincipal, accounts: Accounts) -> None:
    await accounts.groups.delete(principal, GroupId.parse(group_id))


@access_router.post(
    "/accounts/groups/{group_id}/members",
    summary="Put a person into a group",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def add_group_member(
    group_id: str, body: GroupMemberBody, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.group_members.add_member(
        principal, GroupId.parse(group_id), UserId.parse(body.user_id)
    )


@access_router.post(
    "/accounts/groups/{group_id}/member-suggestions",
    summary="Accounts to put into a group, matching what was typed (for its managers)",
    description=(
        "Active accounts not in the group yet, whose name has a word starting with the query "
        "or whose email is the whole query. Each carries only its name and a masked email. A "
        "query under three characters suggests nobody."
    ),
    responses={
        **_RESPONSES,
        429: problem_response_documentation("`rate_limited`: wait and try again."),
    },
)
async def suggest_group_members(
    group_id: str,
    body: MemberSuggestionQueryBody,
    request: Request,
    principal: CurrentPrincipal,
    accounts: Accounts,
) -> list[AccountSuggestionBody]:
    suggestions = await accounts.group_members.suggest(
        principal, GroupId.parse(group_id), body.query, client_address(request)
    )
    return [AccountSuggestionBody.of(suggestion) for suggestion in suggestions]


@access_router.delete(
    "/accounts/groups/{group_id}/members/{user_id}",
    summary="Take a person out of a group",
    status_code=HTTPStatus.NO_CONTENT,
    responses=_RESPONSES,
)
async def remove_group_member(
    group_id: str, user_id: str, principal: CurrentPrincipal, accounts: Accounts
) -> None:
    await accounts.group_members.remove_member(
        principal, GroupId.parse(group_id), UserId.parse(user_id)
    )
