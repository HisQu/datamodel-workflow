"""Who held what in a project at a time, after the move to groups as permission sets
(permissions revision 3, accepted by Johannes on 1 Nov 2026; Q-67): replay the group events of
the installation and the project up to that time. The move records every group, member and
inclusion it made as events, so the replay starts from it.

The installation's Administrators hold no project grants, and Everyone counts for every
account, so it is given apart. Nothing here reads a database or a clock.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.accounts.domain.groups import Group, GroupName
from dmw.accounts.domain.permission_history import (
    HeldCuration,
    PermissionChange,
    ProjectPermissions,
)
from dmw.accounts.domain.permission_state import (
    GroupInclusion,
    GroupPermissions,
    PermissionState,
)

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from dmw.accounts.domain.identifiers import CuratorAssignmentId, GroupId
    from dmw.accounts.domain.permission_history import GroupChangeRecord, PermissionEvent
    from dmw.accounts.domain.permission_sets import GrantSet
    from dmw.kernel.ids import ProjectId


def group_permissions_at(
    project_id: ProjectId,
    events: Iterable[PermissionEvent],
    at: datetime,
    *,
    everyone: GroupId | None,
    project_groups_view: bool,
) -> ProjectPermissions:
    """`events`: the project's and the installation's own, in any order. `everyone`: the
    Everyone group, whose members are every account. `project_groups_view`: whether the
    installation ran with PRV-173 at `at`."""
    state = PermissionState(groups={}, permissions={}, members={}, inclusions={}, orders={})
    curations: dict[CuratorAssignmentId, HeldCuration] = {}
    for event in sorted(events, key=lambda event: event.id.value):
        if event.at > at or event.project_id not in {None, project_id}:
            continue
        if event.group_change is not None:
            state = _applied(state, event, event.group_change)
        elif event.curation is not None and event.user_id is not None:
            if event.change is PermissionChange.CURATION_GRANTED:
                curations[event.curation.assignment_id] = HeldCuration(
                    assignment_id=event.curation.assignment_id,
                    user_id=event.user_id,
                    scope=event.curation.scope,
                )
            elif event.change is PermissionChange.CURATION_REVOKED:
                curations.pop(event.curation.assignment_id, None)
    state = replace(state, project_groups_view=project_groups_view)
    people = {person for members in state.members.values() for person in members}
    held = {
        person: frozenset(
            grant
            for holding in state.project_holdings(person, project_id).holdings
            for grant in holding.grants
        )
        for person in people
    }
    return ProjectPermissions(
        project_id=project_id,
        at=at,
        held={person: grants for person, grants in held.items() if grants},
        curations=tuple(c for c in curations.values() if c.scope.item_id is not None),
        everyone=state.grants_in(everyone, project_id) if everyone is not None else frozenset(),
    )


def _applied(  # noqa: PLR0911 - one answer per kind of group event
    state: PermissionState, event: PermissionEvent, record: GroupChangeRecord
) -> PermissionState:
    group_id = record.group_id
    actor = event.actor
    if actor is None:  # every group event names who made it, the move's own included
        return state
    match event.change:
        case PermissionChange.GROUP_MADE | PermissionChange.GROUP_CHANGED:
            known = state.groups.get(group_id)
            project_id = event.project_id
            if known is not None:
                project_id = known.project_id
            group = Group(
                id=group_id,
                name=GroupName(record.group_name or "-"),
                project_id=project_id,
                parent_id=record.parent_id,
                created_by=actor,
                created_at=event.at,
            )
            previous = state.permissions.get(group_id)
            grants: GrantSet = (
                record.grants
                if record.grants is not None
                else (previous.grants if previous is not None else frozenset())
            )
            return state.with_group(
                group,
                GroupPermissions(
                    group_id=group_id,
                    project_id=project_id,
                    system=previous.system if previous is not None else None,
                    grants=grants,
                    changed_by=group.created_by,
                    changed_at=event.at,
                ),
            )
        case PermissionChange.GROUP_GRANTS_CHANGED:
            if group_id in state.permissions and record.grants is not None:
                return state.with_grants(group_id, record.grants)
        case PermissionChange.GROUP_MEMBER_ADDED if event.user_id is not None:
            return state.with_member(group_id, event.user_id)
        case PermissionChange.GROUP_MEMBER_REMOVED if event.user_id is not None:
            return state.without_member(group_id, event.user_id)
        case PermissionChange.GROUP_INCLUDED | PermissionChange.GROUP_OVERRIDES_CHANGED:
            if event.project_id is not None:
                return state.with_inclusion(
                    GroupInclusion(
                        project_id=event.project_id,
                        group_id=group_id,
                        overrides=dict(record.overrides or {}),
                        included_by=actor,
                        included_at=event.at,
                    )
                )
        case PermissionChange.GROUP_EXCLUDED if event.project_id is not None:
            return state.without_inclusion(event.project_id, group_id)
        case PermissionChange.GROUP_REMOVED:
            return _without_group(state, group_id)
        case _:
            pass
    return state


def _without_group(state: PermissionState, group_id: GroupId) -> PermissionState:
    return PermissionState(
        groups={g: group for g, group in state.groups.items() if g != group_id},
        permissions={g: p for g, p in state.permissions.items() if g != group_id},
        members={g: m for g, m in state.members.items() if g != group_id},
        inclusions={key: i for key, i in state.inclusions.items() if key[1] != group_id},
        orders=state.orders,
    )
