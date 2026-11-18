"""Which project permissions existed when (Q-67): the history of grants, revocations and
rule changes (ST-1), and who held which role and curation at a given time. For project
administrators and administrators (`manage_members`).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from typing import Annotated, Final

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, Field

from dmw.accounts import (
    AccountsModule,
    ItemKindName,
    PageRuleFacts,
    PermissionChange,
    PermissionEvent,
    ProjectPermissions,
    ProjectRole,
    ProjectRuleName,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.access.bodies import (
    GrantBody,
    OverrideBody,
    PersonBody,
    display_names,
    person_body,
)
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.project_settings import (
    HistoryGroupBody,
    ProjectRulesBody,
    rule_groups_body,
)
from dmw.api.routes.accounts.responses import ResponseBody
from dmw.kernel.ids import ItemId, ProjectId, UserId

DEFAULT_HISTORY_LIMIT: Final = 200
MAXIMUM_HISTORY_LIMIT: Final = 1000

permission_history_router = APIRouter(prefix="/projects", tags=["projects"])

_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such project."),
}


class PermissionEventBody(ResponseBody):
    id: str
    change: PermissionChange
    user: PersonBody | None = Field(description="None for a rule change.")
    role: ProjectRole | None
    assignment_id: str | None
    item_kind: str | None
    item_id: str | None = Field(description="None for a kind-wide curation.")
    actor: PersonBody | None = Field(description="None for an event rebuilt from old records.")
    at: datetime
    reconstructed: bool
    changed_rules: list[ProjectRuleName] | None = Field(
        description="For a rule record: the rules it set or changed."
    )
    reason: str | None = Field(
        description="Why the rules were changed; empty for a project's first rules."
    )
    rules_before: ProjectRulesBody | None = Field(
        default=None,
        description="For a rule record after the project's first: the rules in force before it.",
    )
    rules_after: ProjectRulesBody | None = Field(
        default=None, description="For a rule record: the rules it set, the whole set."
    )
    rule_groups: list[HistoryGroupBody] | None = Field(
        default=None,
        description="For a rule record: the project's groups its rules before and after name, by "
        "their names then; a group missing here has no name in the project's history.",
    )
    group: HistoryGroupBody | None = Field(
        default=None,
        description="For a group's role (F18) or curation (F133): the group and its name then.",
    )
    new_members_join_readers: bool = Field(
        default=False,
        description="For a group's removal: it was the group new members joined, so from then "
        "on they join Readers.",
    )
    curated_kinds: list[str] | None = Field(
        default=None, description="For a group's curation: the kinds it curates from then on."
    )
    grants: list[GrantBody] | None = Field(
        default=None, description="For a group made or its set changed: its set from then on."
    )
    overrides: list[OverrideBody] | None = Field(
        default=None,
        description="For an installation group the project included: what it switched on or off.",
    )
    group_order: list[str] | None = Field(
        default=None, description="For a reorder: the list from then on, first on top."
    )
    join_link_id: str | None = Field(
        default=None,
        description="The join link made, revoked or joined through (#192.2); None otherwise.",
    )


class HeldGrantsBody(ResponseBody):
    user: PersonBody
    grants: list[GrantBody] = Field(description="What they held in the project then.")


class HeldCurationBody(ResponseBody):
    assignment_id: str
    user: PersonBody
    item_kind: str
    item_id: str | None


class ProjectPermissionsBody(ResponseBody):
    at: datetime
    held: list[HeldGrantsBody] = Field(description="Person by person, through their groups.")
    everyone: list[GrantBody] = Field(description="What every account held there then.")
    curations: list[HeldCurationBody] = Field(description="Curators of single items then.")
    item_curators: list[PersonBody] | None = Field(
        description="With item_kind and item_id: who could review that item then."
    )


@permission_history_router.get(
    "/{project_id}/permission-history",
    summary="Grants and revocations of memberships, roles and curations, oldest first",
    responses=_RESPONSES,
)
async def list_permission_history(
    project_id: str,
    principal: CurrentPrincipal,
    accounts: Accounts,
    limit: Annotated[int, Query(ge=1, le=MAXIMUM_HISTORY_LIMIT)] = DEFAULT_HISTORY_LIMIT,
) -> list[PermissionEventBody]:
    project = ProjectId.parse(project_id)
    events = await accounts.permission_history.history(principal, project, limit=limit)
    rules = await accounts.permission_history.rule_facts(principal, project, events)
    names = await display_names(
        accounts,
        [event.user_id for event in events if event.user_id is not None]
        + [event.actor for event in events if event.actor is not None],
    )
    return [_event_body(event, names, rules) for event in events]


@permission_history_router.get(
    "/{project_id}/permissions",
    summary="What each person held in the project at a time, and who curated single items",
    responses=_RESPONSES,
)
async def read_permissions_at(  # noqa: PLR0913 - path, query and dependencies
    project_id: str,
    *,
    at: AwareDatetime,
    principal: CurrentPrincipal,
    accounts: Accounts,
    item_kind: str | None = None,
    item_id: str | None = None,
) -> ProjectPermissionsBody:
    permissions = await accounts.permission_history.permissions_at(
        principal, ProjectId.parse(project_id), at
    )
    return await _permissions_body(accounts, permissions, item_kind, item_id)


async def _permissions_body(
    accounts: AccountsModule,
    permissions: ProjectPermissions,
    item_kind: str | None,
    item_id: str | None,
) -> ProjectPermissionsBody:
    item_curators = (
        permissions.curators_of(ItemKindName(item_kind), ItemId.parse(item_id))
        if item_kind is not None and item_id is not None
        else None
    )
    names = await display_names(
        accounts,
        [*permissions.held, *(held.user_id for held in permissions.curations)],
    )
    return ProjectPermissionsBody(
        at=permissions.at,
        held=[
            HeldGrantsBody(
                user=person_body(user_id, names),
                grants=[GrantBody.of(grant) for grant in sorted(grants, key=str)],
            )
            for user_id, grants in sorted(permissions.held.items(), key=lambda item: str(item[0]))
        ],
        everyone=[GrantBody.of(grant) for grant in sorted(permissions.everyone, key=str)],
        curations=[
            HeldCurationBody(
                assignment_id=str(held.assignment_id),
                user=person_body(held.user_id, names),
                item_kind=held.scope.item_kind.name,
                item_id=str(held.scope.item_id) if held.scope.item_id is not None else None,
            )
            for held in permissions.curations
        ],
        item_curators=(
            None
            if item_curators is None
            else [person_body(user_id, names) for user_id in sorted(item_curators, key=str)]
        ),
    )


def _event_body(
    event: PermissionEvent, names: dict[UserId, str], facts: PageRuleFacts
) -> PermissionEventBody:
    rules = facts.changes.get(event.id)
    curation = event.curation
    settings = event.settings
    group = event.group or event.group_curation or event.group_change
    change = event.group_change
    return PermissionEventBody(
        id=str(event.id),
        change=event.change,
        user=person_body(event.user_id, names) if event.user_id is not None else None,
        role=event.membership.role
        if event.membership is not None
        else (event.group.role if event.group is not None else None),
        assignment_id=str(curation.assignment_id) if curation is not None else None,
        item_kind=curation.scope.item_kind.name if curation is not None else None,
        item_id=(
            str(curation.scope.item_id)
            if curation is not None and curation.scope.item_id is not None
            else None
        ),
        actor=person_body(event.actor, names) if event.actor is not None else None,
        at=event.at,
        reconstructed=event.reconstructed,
        changed_rules=sorted(settings.changed) if settings is not None else None,
        rules_before=None
        if rules is None or rules.before is None
        else ProjectRulesBody.of(rules.before),
        rules_after=None if rules is None else ProjectRulesBody.of(rules.after),
        rule_groups=None if rules is None else rule_groups_body(rules.group_names),
        reason=settings.reason if settings is not None else (change.reason if change else None),
        new_members_join_readers=event.id in facts.new_member_group_removals,
        group=HistoryGroupBody(group_id=str(group.group_id), name=group.group_name)
        if group is not None
        else None,
        curated_kinds=sorted(kind.name for kind in event.group_curation.kinds)
        if event.group_curation is not None
        else None,
        grants=[GrantBody.of(grant) for grant in sorted(change.grants, key=str)]
        if change is not None and change.grants is not None
        else None,
        overrides=[
            OverrideBody(
                permission=grant.permission,
                item_kind=None if grant.kind is None else grant.kind.name,
                override=value,
            )
            for grant, value in sorted(change.overrides.items(), key=lambda item: str(item[0]))
        ]
        if change is not None and change.overrides is not None
        else None,
        group_order=[str(group_id) for group_id in event.order] if event.order else None,
        join_link_id=str(change.join_link_id)
        if change is not None and change.join_link_id is not None
        else None,
    )
