"""How each kind of today's grant reads in groups as permission sets (permissions revision 3,
R3-6; accepted by Johannes on 1 Nov 2026). The migration maps every record with these, and a
change made after it maps the same way, which the transition proof checks.

Groups DMW makes for the mapping have identifiers derived from what they stand for, so
making one twice makes it once.
"""

from __future__ import annotations

import hashlib
import uuid
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.groups import Group, GroupName
from dmw.accounts.domain.identifiers import GroupId, PermissionEventId
from dmw.accounts.domain.permission_history import (
    GroupChangeRecord,
    PermissionChange,
    PermissionEvent,
)
from dmw.accounts.domain.permission_sets import (
    ROLE_PRESETS,
    STARTER_GROUP_OF_ROLE,
    Grant,
    Override,
    Permission,
    SystemGroup,
    curating,
)
from dmw.accounts.domain.permission_state import GroupInclusion, GroupPermissions
from dmw.accounts.domain.projects import ProjectRole
from dmw.kernel.ids import TypedIdentifier

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from dmw.accounts.domain.permission_sets import GrantSet
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.values import ItemKindName
    from dmw.kernel.ids import ProjectId, UserId

MIGRATION_NAME: Final = "permission_groups_r3"
_DERIVED_AT_MILLISECONDS: Final = 1_793_491_200_000
"""2026-11-01T00:00:00Z, the time part of every identifier the migration derives."""
_ROLE_ORDER: Final = (
    ProjectRole.READER,
    ProjectRole.CONTRIBUTOR,
    ProjectRole.PROJECT_ADMINISTRATOR,
)


def derived_id[Identifier: TypedIdentifier](kind: type[Identifier], seed: str) -> Identifier:
    """A UUIDv7 identifier of `kind` that depends on `seed` only: the same record each time."""
    random_bits = int.from_bytes(hashlib.sha256(f"{MIGRATION_NAME}/{seed}".encode()).digest()[:10])
    value = (_DERIVED_AT_MILLISECONDS << 80) | random_bits
    value = (value & ~(0xF << 76)) | (0x7 << 76)  # version 7
    value = (value & ~(0x3 << 62)) | (0x2 << 62)  # RFC 4122 variant
    return kind(uuid.UUID(int=value))


def baseline_events(
    state: PermissionState, *, actor: UserId, at: datetime
) -> list[PermissionEvent]:
    """What the move made, as history events: each group with its set, each member, each
    inclusion, so the permission history replays from the move (Q-67). Each has an identifier
    derived from what it records, so a run stopped part way records each once."""
    events: list[PermissionEvent] = []

    def event(
        seed: str,
        project_id: ProjectId | None,
        change: PermissionChange,
        record: GroupChangeRecord,
        user_id: UserId | None = None,
    ) -> PermissionEvent:
        return PermissionEvent(
            id=derived_id(PermissionEventId, f"baseline/{seed}"),
            project_id=project_id,
            change=change,
            user_id=user_id,
            membership=None,
            curation=None,
            settings=None,
            actor=actor,
            at=at,
            reconstructed=True,
            group_change=record,
        )

    for group in state.groups.values():
        grants = state.own_grants(group.id)
        events.append(
            event(
                f"group/{group.id}",
                group.project_id,
                PermissionChange.GROUP_MADE,
                GroupChangeRecord(
                    group_id=group.id,
                    group_name=group.name.text,
                    parent_id=group.parent_id,
                    grants=grants,
                ),
            )
        )
        events.extend(
            event(
                f"member/{group.id}/{user_id}",
                group.project_id,
                PermissionChange.GROUP_MEMBER_ADDED,
                GroupChangeRecord(group_id=group.id, group_name=group.name.text),
                user_id,
            )
            for user_id in sorted(state.members.get(group.id, frozenset()), key=str)
        )
    for (project_id, group_id), inclusion in state.inclusions.items():
        events.append(
            event(
                f"inclusion/{project_id}/{group_id}",
                project_id,
                PermissionChange.GROUP_INCLUDED,
                GroupChangeRecord(
                    group_id=group_id,
                    group_name=state.groups[group_id].name.text,
                    overrides=inclusion.overrides,
                ),
            )
        )
    return events


def upward_closed(roles: frozenset[ProjectRole]) -> bool:
    """Whether every role stronger than one in `roles` is in it too."""
    held = [role in roles for role in _ROLE_ORDER]
    return all(held[index + 1] for index in range(len(held) - 1) if held[index])


def legacy_part(
    role: ProjectRole | None,
    kinds: Iterable[ItemKindName],
    *,
    release_roles: frozenset[ProjectRole],
    server_keys: bool,
) -> GrantSet:
    """What a group's role, curation and naming for the server's keys gave in one project."""
    grants = set(ROLE_PRESETS[role]) if role is not None else set[Grant]()
    grants |= curating(kinds)
    if role is not None and role in release_roles and upward_closed(release_roles):
        grants.add(Grant(Permission.RELEASE))
    if server_keys:
        grants.add(Grant(Permission.SERVER_KEYS))
    return frozenset(grants)


def made_group(  # noqa: PLR0913 - what a made group is, by keyword
    state: PermissionState,
    *,
    seed: str,
    name: str,
    project_id: ProjectId | None,
    system: SystemGroup | None,
    grants: GrantSet,
    actor: UserId,
    at: datetime,
) -> tuple[PermissionState, GroupId, bool]:
    """A group DMW makes, once: the state with it, its identifier, and whether its name took
    a number because the name was taken in its scope. Made already (a migration run again
    after it stopped part way), it keeps its record and gets these grants."""
    group_id = derived_id(GroupId, seed)
    permissions = GroupPermissions(
        group_id=group_id,
        project_id=project_id,
        system=system,
        grants=grants,
        changed_by=actor,
        changed_at=at,
    )
    existing = state.groups.get(group_id)
    if existing is not None:
        return state.with_group(existing, permissions), group_id, False
    taken = {group.name.key for group in state.groups.values() if group.project_id == project_id}
    unique = _unique_name(name, taken)
    group = Group(
        id=group_id,
        name=GroupName(unique),
        project_id=project_id,
        parent_id=None,
        created_by=actor,
        created_at=at,
    )
    return state.with_group(group, permissions), group_id, unique != name


def starter_group(state: PermissionState, project_id: ProjectId, role: ProjectRole) -> GroupId:
    """The project's starter group for a former role."""
    group_id = state.system_group(STARTER_GROUP_OF_ROLE[role], project_id)
    if group_id is None:
        message = f"Project {project_id} has no starter groups yet."
        raise ValueError(message)
    return group_id


def with_kind_curations(  # noqa: PLR0913 - the curation and who signs it
    state: PermissionState,
    project_id: ProjectId,
    user_id: UserId,
    kinds: frozenset[ItemKindName],
    *,
    curatable_kinds: frozenset[ItemKindName],
    actor: UserId,
    at: datetime,
) -> PermissionState:
    """The person curates exactly `kinds` kind-wide in the project, through Curators when it
    is every kind, otherwise through a group curating just those."""
    for group_id in _curator_groups(state, project_id):
        state = state.without_member(group_id, user_id)
    if not kinds:
        return state
    if kinds == curatable_kinds:
        curators = state.system_group(SystemGroup.CURATORS, project_id)
        if curators is not None:
            return state.with_member(curators, user_id)
    count = len(kinds)
    state, group_id, _ = made_group(
        state,
        seed=_curators_seed(project_id, curating(kinds)),
        name=f"Curators of {count} {'kind' if count == 1 else 'kinds'}",
        project_id=project_id,
        system=None,
        grants=curating(kinds),
        actor=actor,
        at=at,
    )
    return state.with_member(group_id, user_id)


def with_group_part(  # noqa: PLR0913 - the part and who signs it
    state: PermissionState,
    project_id: ProjectId,
    group_id: GroupId,
    part: GrantSet,
    *,
    actor: UserId,
    at: datetime,
) -> PermissionState:
    """A project group's grants become `part`; an installation group is included with `part`
    switched on there, or no longer included when `part` is empty."""
    group = state.groups[group_id]
    if group.project_id == project_id:
        return state.with_grants(group_id, part)
    if not part:
        return state.without_inclusion(project_id, group_id)
    return state.with_inclusion(
        GroupInclusion(
            project_id=project_id,
            group_id=group_id,
            overrides=dict.fromkeys(sorted(part, key=str), Override.ON),
            included_by=actor,
            included_at=at,
        )
    )


def _curator_groups(state: PermissionState, project_id: ProjectId) -> list[GroupId]:
    """The project's Curators and the groups made for curating some kinds."""
    return [
        group_id
        for group_id, permissions in state.permissions.items()
        if permissions.project_id == project_id
        and (
            permissions.system is SystemGroup.CURATORS
            or (
                permissions.system is None
                and permissions.grants
                and all(grant.permission is Permission.CURATE for grant in permissions.grants)
                and group_id == derived_id(GroupId, _curators_seed(project_id, permissions.grants))
            )
        )
    ]


def _curators_seed(project_id: ProjectId, grants: GrantSet) -> str:
    names = sorted(grant.kind.name for grant in grants if grant.kind is not None)
    return f"{project_id}/curators/{','.join(names)}"


def _unique_name(name: str, taken: set[str]) -> str:
    if name.casefold() not in taken:
        return name
    number = 2
    while f"{name} {number}".casefold() in taken:
        number += 1
    return f"{name} {number}"
