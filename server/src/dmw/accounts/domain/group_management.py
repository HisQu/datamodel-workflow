"""Who manages whom, and who may give what (permissions revision 3, GS-3 and GS-4; accepted
by Johannes on 1 Nov 2026).

Each scope keeps one ordered list: the installation's groups, or a project's own groups and the
installation groups it includes. The order decides management only. Managing a group needs the
scope's manage permission, which the permission check answers, and the group strictly below
one's highest group in that list; the installation's Administrators stand above every list and
manage Administrators too, as a project's Administrators manage theirs.

Every change that could give someone a permission passes one check over its **effective
delta**: what anyone would newly hold, through nesting and inclusion too (`ungivable`). Curate
is given by whoever may manage the group; the server's keys only by holders of "Manage server
keys and budgets"; every other permission only by someone who holds it in that scope. Nothing
here reads a database or a clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.groups import check_parent
from dmw.accounts.domain.permission_sets import (
    FIXED_PROJECT_ADMINISTRATOR_GRANTS,
    INSTALLATION_PERMISSIONS,
    Grant,
    Permission,
    SystemGroup,
)
from dmw.accounts.domain.users import AccountKind, AccountState
from dmw.accounts.domain.values import invalid_value

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.users import User
    from dmw.kernel.ids import ProjectId, UserId

_PINNED_ON_TOP = frozenset({SystemGroup.ADMINISTRATORS, SystemGroup.PROJECT_ADMINISTRATORS})


class KeptMember(StrEnum):
    """Why a member stays in a group whoever asks (GS-3)."""

    INSTALLATION_ACCOUNT = "installation_account"
    LAST_ADMINISTRATOR = "last_administrator"
    LAST_PROJECT_ADMINISTRATOR = "last_project_administrator"


_KEPT_ACTIVE: Final = {
    SystemGroup.ADMINISTRATORS: KeptMember.LAST_ADMINISTRATOR,
    SystemGroup.PROJECT_ADMINISTRATORS: KeptMember.LAST_PROJECT_ADMINISTRATOR,
}
KEPT_ACTIVE_GROUPS: Final = frozenset(_KEPT_ACTIVE)
"""The groups that keep one of their people active, so taking someone out reads accounts."""


def kept_member(
    state: PermissionState,
    group_id: GroupId,
    user_id: UserId,
    *,
    active: frozenset[UserId],
    installation: UserId | None,
) -> KeptMember | None:
    """Why the person stays in the group whoever asks, or None: the installation's own account
    keeps its place, and the installation's Administrators and each project's keep another of
    their people active (`active`: the accounts `active_person` says so of)."""
    if user_id == installation:
        return KeptMember.INSTALLATION_ACCOUNT
    system = _system(state, group_id)
    kept = None if system is None else _KEPT_ACTIVE.get(system)
    if kept is None or (state.members.get(group_id, frozenset()) - {user_id}) & active:
        return None
    return kept


def active_person(user: User) -> bool:
    """An account that keeps an Administrators group going: active, and a person's, since the
    installation's own account signs nobody in."""
    return user.state is AccountState.ACTIVE and user.kind is not AccountKind.INSTALLATION


@dataclass(frozen=True, slots=True)
class ScopedGrant:
    """A grant in one scope: the installation (`project_id` None) or one project."""

    project_id: ProjectId | None
    grant: Grant


def scope_list(state: PermissionState, project_id: ProjectId | None) -> tuple[GroupId, ...]:
    """The scope's list, first on top: the stored order of the groups still in the scope, any
    missing ones above the bottom pin, Administrators on top, Everyone last, and each
    installation group right below its parent."""
    members = _scope_members(state, project_id)
    stored = state.orders.get(project_id)
    known = [group_id for group_id in (stored.group_ids if stored else ()) if group_id in members]
    missing = sorted(
        members - set(known),
        key=lambda group_id: (state.groups[group_id].created_at, str(group_id)),
    )
    top = [
        group_id for group_id in (*known, *missing) if _system(state, group_id) in _PINNED_ON_TOP
    ]
    bottom = [
        group_id
        for group_id in (*known, *missing)
        if _system(state, group_id) is SystemGroup.EVERYONE
    ]
    middle = [group_id for group_id in (*known, *missing) if group_id not in {*top, *bottom}]
    ordered = (*top, *middle, *bottom)
    return _tree_ordered(state, ordered) if project_id is None else ordered


def check_reorder(
    state: PermissionState,
    project_id: ProjectId | None,
    proposed: Iterable[GroupId],
    *,
    actor: UserId,
    administrator: bool,
) -> tuple[GroupId, ...]:
    """Refuse a new order that names other groups, moves a pinned group, separates a child from
    its parent, or moves a group the actor may not manage; return it otherwise."""
    current = scope_list(state, project_id)
    new = tuple(proposed)
    if sorted(map(str, new)) != sorted(map(str, current)) or len(set(new)) != len(new):
        raise _invalid_order(reason="The order names exactly the groups of this list, once each.")
    if project_id is None and _tree_ordered(state, new) != new:
        raise _invalid_order(reason="A group sits right below the group it is inside.")
    for index, group_id in enumerate(current):
        fixed = _system(state, group_id) in {*_PINNED_ON_TOP, SystemGroup.EVERYONE} or not (
            may_manage_group(
                state, group_id, project_id=project_id, actor=actor, administrator=administrator
            )
        )
        if fixed and new[index] != group_id:
            raise _invalid_order(
                reason="Only groups below your highest group move; pinned groups stay in place."
            )
    return new


def highest_rank(
    state: PermissionState, user_id: UserId, project_id: ProjectId | None
) -> int | None:
    """The position of the person's highest group in the scope's list; None if none is in it."""
    reaching = state.groups_reaching(user_id)
    for index, group_id in enumerate(scope_list(state, project_id)):
        if group_id in reaching:
            return index
    return None


def may_manage_group(
    state: PermissionState,
    group_id: GroupId,
    *,
    project_id: ProjectId | None,
    actor: UserId,
    administrator: bool,
) -> bool:
    """The rank half of managing a group in a list; the permission check answers the scope's
    manage permission. Administrators manage every list, and Administrators themselves."""
    if administrator:
        return True
    order = scope_list(state, project_id)
    if group_id not in order:
        return False
    rank = highest_rank(state, actor, project_id)
    if rank is None:
        return False
    target = order.index(group_id)
    pinned_own = target == rank and _system(state, group_id) is SystemGroup.PROJECT_ADMINISTRATORS
    return target > rank or pinned_own


def may_manage_person(
    state: PermissionState,
    user_id: UserId,
    *,
    project_id: ProjectId | None,
    actor: UserId,
    administrator: bool,
) -> bool:
    """Taking someone out of a group of the list, or disabling their account, needs their
    highest group there below the actor's (Discord's kick rule)."""
    if administrator:
        return True
    target = highest_rank(state, user_id, project_id)
    rank = highest_rank(state, actor, project_id)
    return rank is not None and (target is None or target > rank)


def held_everywhere(state: PermissionState, user_id: UserId) -> frozenset[ScopedGrant]:
    """Every grant the person holds, in the installation and in each project. Project grants
    count only with View there, as in the permission check."""
    held = {ScopedGrant(None, grant) for grant in installation_grants_held(state, user_id)}
    for project_id in _projects(state):
        grants = {
            grant
            for holding in state.project_holdings(user_id, project_id).holdings
            for grant in holding.grants
        }
        if Grant(Permission.VIEW) in grants:
            held |= {ScopedGrant(project_id, grant) for grant in grants}
    return frozenset(held)


def installation_grants_held(state: PermissionState, user_id: UserId) -> frozenset[Grant]:
    """What the person's installation groups give at the installation: their whole sets, so
    a holder of a project permission there may put it on another installation group."""
    return frozenset(
        grant
        for group_id in state.groups_reaching(user_id)
        if (group := state.groups.get(group_id)) is not None and group.project_id is None
        for grant in state.own_grants(group_id)
    )


def may_give(
    state: PermissionState,
    scoped: ScopedGrant,
    *,
    actor: UserId,
    administrator: bool,
    joining: bool = False,
) -> bool:
    """Whether the actor may give this grant in its scope (GS-4). Curate needs only managing
    the group, which the caller has checked. The server's keys need "Manage server keys and
    budgets" to be switched on; `joining`, a change that only puts people into groups that
    have them already, is the groups' managers' choice (Johannes, 28 Oct)."""
    if administrator or scoped.grant.permission is Permission.CURATE:
        return True
    if scoped.grant.permission is Permission.SERVER_KEYS:
        if joining:
            return True
        return Grant(Permission.MANAGE_SERVER_KEYS) in installation_grants_held(state, actor)
    if scoped.project_id is None or scoped.grant.permission in INSTALLATION_PERMISSIONS:
        return scoped.grant in installation_grants_held(state, actor)
    return ScopedGrant(scoped.project_id, scoped.grant) in held_everywhere(state, actor)


def ungivable(  # noqa: PLR0913 - the change and who makes it
    before: PermissionState,
    after: PermissionState,
    people: Iterable[UserId],
    *,
    actor: UserId,
    administrator: bool,
    joining: bool = False,
) -> frozenset[ScopedGrant]:
    """What the change gives anyone among `people` that the actor may not give; empty when the
    change may go ahead. `joining`: the change only puts people into groups."""
    return frozenset(
        scoped
        for scoped in newly_given(before, after, people)
        if not may_give(before, scoped, actor=actor, administrator=administrator, joining=joining)
    )


def newly_given(
    before: PermissionState, after: PermissionState, people: Iterable[UserId]
) -> frozenset[ScopedGrant]:
    """What the change gives anyone among `people` that they didn't hold."""
    return frozenset(
        scoped
        for user_id in people
        for scoped in held_everywhere(after, user_id) - held_everywhere(before, user_id)
    )


def check_grants_fit(
    grants: Iterable[Grant], *, project_id: ProjectId | None, system: SystemGroup | None
) -> None:
    """A project's group holds project permissions only; a project's Administrators keep
    their fixed set."""
    held = frozenset(grants)
    if project_id is not None and any(g.permission in INSTALLATION_PERMISSIONS for g in held):
        raise invalid_value(
            field="grants",
            rule="project_permissions",
            message="A project's groups hold project permissions only.",
        )
    if (
        system is SystemGroup.PROJECT_ADMINISTRATORS
        and not held >= FIXED_PROJECT_ADMINISTRATOR_GRANTS
    ):
        raise invalid_value(
            field="grants",
            rule="fixed_grants",
            message="A project's Administrators keep View, See others' Runs, Propose, Manage "
            "people and groups, Change rules and Delete, so nobody locks the project.",
        )


def check_reason(added: Iterable[Grant], reason: str | None) -> None:
    """Switching on the server's keys spends money, so it needs a reason (Q-SK-1)."""
    if Grant(Permission.SERVER_KEYS) in frozenset(added) and not (reason and reason.strip()):
        raise invalid_value(
            field="reason",
            rule="server_keys_reason",
            message="Say why this group may run agents on the server's API keys.",
        )


def check_nesting(state: PermissionState, group: Group) -> None:
    if group.parent_id is None:
        return
    parent = state.groups.get(group.parent_id)
    if parent is None:
        raise invalid_value(field="parent_id", rule="group", message="No group has this ID.")
    if _system(state, parent.id) is not None:
        raise invalid_value(
            field="parent_id",
            rule="system_parent",
            message="DMW's own groups take no groups inside them.",
        )
    installation = {g.id: g for g in state.groups.values() if g.project_id is None}
    check_parent(group, parent, installation)


def _scope_members(state: PermissionState, project_id: ProjectId | None) -> set[GroupId]:
    if project_id is None:
        return {group_id for group_id, group in state.groups.items() if group.project_id is None}
    own = {group_id for group_id, group in state.groups.items() if group.project_id == project_id}
    return own | {
        group_id for (included_in, group_id) in state.inclusions if included_in == project_id
    }


def _projects(state: PermissionState) -> set[ProjectId]:
    return {group.project_id for group in state.groups.values() if group.project_id is not None} | {
        project_id for (project_id, _) in state.inclusions
    }


def _system(state: PermissionState, group_id: GroupId) -> SystemGroup | None:
    permissions = state.permissions.get(group_id)
    return permissions.system if permissions is not None else None


def _tree_ordered(state: PermissionState, order: tuple[GroupId, ...]) -> tuple[GroupId, ...]:
    """The order with each group's children right below it, in their order among themselves."""
    position = {group_id: index for index, group_id in enumerate(order)}
    children: dict[GroupId | None, list[GroupId]] = {}
    for group_id in order:
        parent = state.groups[group_id].parent_id
        children.setdefault(parent if parent in position else None, []).append(group_id)
    result: list[GroupId] = []

    def visit(parent: GroupId | None) -> None:
        for group_id in sorted(children.get(parent, []), key=position.__getitem__):
            result.append(group_id)
            visit(group_id)

    visit(None)
    return tuple(result)


def _invalid_order(*, reason: str) -> Exception:
    return invalid_value(field="group_ids", rule="group_order", message=reason)
