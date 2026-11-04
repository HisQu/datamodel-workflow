"""Who may change whose groups, as the member routes decide it (permissions revision 3, GS-3 and
GS-4; accepted by Johannes on 1 Nov 2026), so the access screens offer only what those routes
accept (`GroupMemberService.add_member`, `remove_member`).

A group's members change by the group's own scope: an installation group's by the
installation's manage permission and list, in a project's list too (GR-4). Putting someone in
gives them nothing the viewer may not give; taking someone out needs their highest group below
the viewer's, and some members stay whoever asks (`kept_member`). Nothing here reads a database
or a clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.accounts.domain.group_management import (
    kept_member,
    may_manage_group,
    may_manage_person,
    scope_list,
    ungivable,
)
from dmw.accounts.domain.permission_sets import SystemGroup

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts.domain.group_management import KeptMember
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class Viewer:
    user_id: UserId
    administrator: bool
    """In the installation's Administrators."""
    may_manage: bool
    """Holds the scope's manage permission (the permission check's answer)."""
    may_manage_accounts: bool
    """Holds the installation's: who is in an installation group changes by it, in a project's
    list too (the permission check's answer)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountStanding:
    """What taking people out reads of their accounts (`kept_member`)."""

    active: frozenset[UserId]
    """The accounts `active_person` says keep an Administrators group going."""
    installation: UserId | None
    """The installation's own account, which keeps its place."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonGroupChanges:
    """What the viewer may change of one person's groups in a scope's list."""

    addable: tuple[GroupId, ...]
    """The groups they may be put into, first on top; none that reaches them already."""
    removable: tuple[GroupId, ...]
    """The groups they may be taken out of."""
    kept: Mapping[GroupId, KeptMember]
    """The groups the viewer could take them out of but that keep them whoever asks, and why."""


def members_manageable(state: PermissionState, group_id: GroupId, viewer: Viewer) -> bool:
    """Both member routes' first checks: the manage permission of the group's own scope, and
    the group below the viewer's highest there. Everyone, every account, has no members."""
    record = state.permissions.get(group_id)
    if record is not None and record.system is SystemGroup.EVERYONE:
        return False
    scope = state.groups[group_id].project_id
    holds = viewer.may_manage_accounts if scope is None else viewer.may_manage
    return holds and may_manage_group(
        state, group_id, project_id=scope, actor=viewer.user_id, administrator=viewer.administrator
    )


def removable_members(
    state: PermissionState,
    group_id: GroupId,
    viewer: Viewer,
    standing: AccountStanding,
    members: frozenset[UserId],
) -> frozenset[UserId]:
    """Those of `members` the viewer may take out of the group (`remove_member`)."""
    if not members_manageable(state, group_id, viewer):
        return frozenset()
    return frozenset(
        user_id
        for user_id in members
        if _outranked(state, group_id, user_id, viewer)
        and kept_member(
            state, group_id, user_id, active=standing.active, installation=standing.installation
        )
        is None
    )


def person_group_changes(  # noqa: PLR0913 - the person, who asks, and what the routes read
    state: PermissionState,
    project_id: ProjectId | None,
    user_id: UserId,
    viewer: Viewer,
    standing: AccountStanding,
    *,
    joinable: bool,
) -> PersonGroupChanges:
    """The groups of the scope's list the viewer may put the person into, take them out of,
    and those that keep them. `joinable`: the account may be put into a project's groups (the
    users store's `find_joinable`); an installation group takes any account."""
    addable: list[GroupId] = []
    removable: list[GroupId] = []
    kept: dict[GroupId, KeptMember] = {}
    reaching = state.groups_reaching(user_id)
    for group_id in scope_list(state, project_id):
        if not members_manageable(state, group_id, viewer):
            continue
        if user_id in state.members.get(group_id, frozenset()):
            if not _outranked(state, group_id, user_id, viewer):
                continue
            reason = kept_member(
                state, group_id, user_id, active=standing.active, installation=standing.installation
            )
            if reason is None:
                removable.append(group_id)
            else:
                kept[group_id] = reason
        elif group_id not in reaching and _may_join(
            state, group_id, user_id, viewer, joinable=joinable
        ):
            addable.append(group_id)
    return PersonGroupChanges(addable=tuple(addable), removable=tuple(removable), kept=kept)


def _outranked(state: PermissionState, group_id: GroupId, user_id: UserId, viewer: Viewer) -> bool:
    """`remove_member`'s check of the person: their highest group in the group's own scope is
    below the viewer's."""
    return may_manage_person(
        state,
        user_id,
        project_id=state.groups[group_id].project_id,
        actor=viewer.user_id,
        administrator=viewer.administrator,
    )


def _may_join(
    state: PermissionState, group_id: GroupId, user_id: UserId, viewer: Viewer, *, joinable: bool
) -> bool:
    """`add_member`'s checks of the person: a project's group takes only an account that may
    join projects, and putting them in gives them nothing the viewer may not give (GS-4)."""
    if state.groups[group_id].project_id is not None and not joinable:
        return False
    joined = state.with_member(group_id, user_id)
    return not ungivable(
        state,
        joined,
        (user_id,),
        actor=viewer.user_id,
        administrator=viewer.administrator,
        joining=True,
    )
