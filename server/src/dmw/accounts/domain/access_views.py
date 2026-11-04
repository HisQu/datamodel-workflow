"""What the access screens show, folded from one `PermissionState` (permissions revision 3,
R3-2 and R3-3; accepted by Johannes on 1 Nov 2026): a scope's ordered list of groups with what
each gives and whom it reaches, the people and their groups, and one person's access panel.

The panel's answers are `assess`'s, so it never decides on its own (R3-5). Nothing here reads
a database or a clock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.accounts.domain.group_management import (
    ScopedGrant,
    may_give,
    may_manage_group,
    may_manage_person,
    scope_list,
)
from dmw.accounts.domain.permission_sets import (
    FIXED_PROJECT_ADMINISTRATOR_GRANTS,
    PROJECT_PERMISSIONS,
    Grant,
    Permission,
    SystemGroup,
    granted_here,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.domain.assessment import AccessDecision
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import GrantSet, Override
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.projects import CurationScope
    from dmw.accounts.domain.values import ItemKindName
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
class ListedGroup:
    group: Group
    system: SystemGroup | None
    grants: GrantSet
    """The group's own set; for an installation group, the installation's."""
    overrides: Mapping[Grant, Override]
    """In a project, for an installation group it includes: what it switched on or off here."""
    effective: GrantSet
    """What the group gives in this scope."""
    fixed: GrantSet
    """What can't be switched off here (a project's Administrators)."""
    members: frozenset[UserId]
    """The people put into it themselves; none for Everyone, which is every account."""
    people: frozenset[UserId]
    """Everyone it reaches: its members and those of the groups inside it."""
    manageable: bool
    """The viewer may change it and its set in this list."""
    members_manageable: bool
    """The viewer may put people into it (`_member_changes`)."""
    removable_members: frozenset[UserId]
    """Its members the viewer may take out."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ListedPerson:
    user_id: UserId
    group_ids: tuple[GroupId, ...]
    """The groups of the list that reach them, highest first."""
    item_curations: frozenset[CurationScope]
    paths: tuple[tuple[GroupId, ...], ...] = ()
    """For each listed group that reaches them through a group inside it, the chain from it
    down to their own group (C11)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessList:
    project_id: ProjectId | None
    revision: int
    groups: tuple[ListedGroup, ...]
    people: tuple[ListedPerson, ...]
    includable: tuple[GroupId, ...]
    """Installation groups the project could include; only for those who manage it."""
    givable: frozenset[Permission]
    """What the viewer may switch on in this scope (GS-4)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class GrantSource:
    group_id: GroupId
    path: tuple[GroupId, ...]
    """From the group that gives it down to the person's own group in it."""
    here: bool
    """Switched on by this project for an installation group it includes."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PanelLine:
    grant: Grant
    decision: AccessDecision
    sources: tuple[GrantSource, ...]
    with_it: tuple[GroupId, ...]
    """The groups of the list that give it here, for a line the person lacks."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonPanel:
    user_id: UserId
    lines: tuple[PanelLine, ...]
    managers: tuple[GroupId, ...]
    """The groups whose people may change this person's access here."""


def access_list(
    state: PermissionState,
    project_id: ProjectId | None,
    viewer: Viewer,
    *,
    accounts: Iterable[UserId],
) -> AccessList:
    """The scope's list as its screen shows it. `accounts`: the accounts it may name."""
    order = scope_list(state, project_id)
    known = frozenset(accounts)
    groups = tuple(_listed(state, group_id, project_id, viewer, known) for group_id in order)
    return AccessList(
        project_id=project_id,
        revision=_revision(state, project_id),
        groups=groups,
        people=_people(state, project_id, order, known),
        includable=_includable(state, project_id, order) if viewer.may_manage else (),
        givable=_givable(state, project_id, viewer),
    )


def person_panel(
    state: PermissionState,
    project_id: ProjectId,
    user_id: UserId,
    decisions: Mapping[Grant, AccessDecision],
) -> PersonPanel:
    """One person's access in a project: each permission with `assess`'s answer, the groups
    and paths that give it, or the groups that would; and who may change their access."""
    order = scope_list(state, project_id)
    lines = tuple(
        PanelLine(
            grant=grant,
            decision=decision,
            sources=_sources(state, project_id, user_id, decision.groups, grant),
            with_it=()
            if decision.allowed
            else tuple(g for g in order if grant in state.grants_in(g, project_id)),
        )
        for grant, decision in decisions.items()
    )
    return PersonPanel(user_id=user_id, lines=lines, managers=_managers(state, project_id, user_id))


@dataclass(frozen=True, slots=True, kw_only=True)
class OfferedAccess:
    """What someone not in any group yet would hold in a project once in these groups: an
    invitation's offer (F133)."""

    grants: GrantSet
    groups: tuple[GroupId, ...]
    """The groups that give something there, highest first."""


def offered_access(
    state: PermissionState, project_id: ProjectId, group_ids: Iterable[GroupId], newcomer: UserId
) -> OfferedAccess:
    """`newcomer` is an identifier nobody has, put into the groups for the fold."""
    joined = state
    for group_id in group_ids:
        if group_id in state.groups:
            joined = joined.with_member(group_id, newcomer)
    holdings = joined.project_holdings(newcomer, project_id)
    order = scope_list(joined, project_id)
    giving = {holding.group_id for holding in holdings.holdings}
    return OfferedAccess(
        grants=frozenset(grant for holding in holdings.holdings for grant in holding.grants),
        groups=tuple(group_id for group_id in order if group_id in giving),
    )


def panel_grants(curatable_kinds: Iterable[ItemKindName]) -> tuple[Grant, ...]:
    """The lines of a project panel: every project permission, Curate once per item kind."""
    return (
        *(
            Grant(permission)
            for permission in Permission
            if permission in PROJECT_PERMISSIONS and permission is not Permission.CURATE
        ),
        *(Grant(Permission.CURATE, kind) for kind in sorted(curatable_kinds, key=str)),
    )


def _listed(
    state: PermissionState,
    group_id: GroupId,
    project_id: ProjectId | None,
    viewer: Viewer,
    accounts: frozenset[UserId],
) -> ListedGroup:
    group = state.groups[group_id]
    record = state.permissions.get(group_id)
    system = record.system if record is not None else None
    own = state.own_grants(group_id)
    inclusion = state.inclusions.get((project_id, group_id)) if project_id is not None else None
    if project_id is None:
        effective = own
    elif inclusion is not None:
        effective = granted_here(own, inclusion.overrides)
    else:
        effective = state.grants_in(group_id, project_id)
    people = frozenset() if system is SystemGroup.EVERYONE else state.people_in(group_id) & accounts
    members = state.members.get(group_id, frozenset()) & accounts
    members_manageable, removable = _member_changes(state, group_id, viewer, members)
    return ListedGroup(
        group=group,
        system=system,
        grants=own,
        overrides=dict(inclusion.overrides) if inclusion is not None else {},
        effective=effective,
        fixed=FIXED_PROJECT_ADMINISTRATOR_GRANTS
        if system is SystemGroup.PROJECT_ADMINISTRATORS
        else frozenset(),
        members=members,
        people=people,
        manageable=viewer.may_manage
        and may_manage_group(
            state,
            group_id,
            project_id=project_id,
            actor=viewer.user_id,
            administrator=viewer.administrator,
        ),
        members_manageable=members_manageable,
        removable_members=removable,
    )


def _member_changes(
    state: PermissionState, group_id: GroupId, viewer: Viewer, members: frozenset[UserId]
) -> tuple[bool, frozenset[UserId]]:
    """Whether the viewer may put people into the group, and which of `members` they may take
    out, as the member routes decide it (`GroupMemberService`): by the group's own scope, so an
    installation group's members by the installation's manage permission and list, also in a
    project's list. Everyone, which is every account, has no members to change."""
    record = state.permissions.get(group_id)
    if record is not None and record.system is SystemGroup.EVERYONE:
        return False, frozenset()
    scope = state.groups[group_id].project_id
    holds = viewer.may_manage_accounts if scope is None else viewer.may_manage
    actor, administrator = viewer.user_id, viewer.administrator
    if not holds or not may_manage_group(
        state, group_id, project_id=scope, actor=actor, administrator=administrator
    ):
        return False, frozenset()
    return True, frozenset(
        user_id
        for user_id in members
        if may_manage_person(
            state, user_id, project_id=scope, actor=actor, administrator=administrator
        )
    )


def _people(
    state: PermissionState,
    project_id: ProjectId | None,
    order: tuple[GroupId, ...],
    accounts: frozenset[UserId],
) -> tuple[ListedPerson, ...]:
    """Everyone a listed group reaches, Everyone aside, and every item curator."""
    reached: set[UserId] = set()
    for group_id in order:
        record = state.permissions.get(group_id)
        if record is None or record.system is not SystemGroup.EVERYONE:
            reached |= state.people_in(group_id)
    curators = {
        user_id
        for (curated_in, user_id) in state.item_curations
        if project_id is not None and curated_in == project_id
    }
    people = []
    for user_id in sorted((reached | curators) & accounts, key=str):
        reaching = state.groups_reaching(user_id)
        listed = tuple(group_id for group_id in order if group_id in reaching)
        direct = [group_id for group_id, members in state.members.items() if user_id in members]
        people.append(
            ListedPerson(
                user_id=user_id,
                group_ids=listed,
                paths=tuple(
                    path for group_id in listed if len(path := _path(state, group_id, direct)) > 1
                ),
                item_curations=state.item_curations.get((project_id, user_id), frozenset())
                if project_id is not None
                else frozenset(),
            )
        )
    return tuple(people)


def _includable(
    state: PermissionState, project_id: ProjectId | None, order: tuple[GroupId, ...]
) -> tuple[GroupId, ...]:
    if project_id is None:
        return ()
    listed = set(order)
    candidates = (
        group_id
        for group_id in scope_list(state, None)
        if group_id not in listed
        and (record := state.permissions.get(group_id)) is not None
        and record.system is not SystemGroup.ADMINISTRATORS
    )
    return tuple(candidates)


def _givable(
    state: PermissionState, project_id: ProjectId | None, viewer: Viewer
) -> frozenset[Permission]:
    """Curate goes with managing a group; the rest by `may_give` in the scope."""
    if not viewer.may_manage:
        return frozenset()
    scope = PROJECT_PERMISSIONS if project_id is not None else frozenset(Permission)
    return frozenset(
        permission
        for permission in scope
        if permission is Permission.CURATE
        or may_give(
            state,
            ScopedGrant(
                project_id if permission in PROJECT_PERMISSIONS else None, Grant(permission)
            ),
            actor=viewer.user_id,
            administrator=viewer.administrator,
        )
    )


def _sources(
    state: PermissionState,
    project_id: ProjectId,
    user_id: UserId,
    giving: Iterable[GroupId],
    grant: Grant,
) -> tuple[GrantSource, ...]:
    direct = [group_id for group_id, people in state.members.items() if user_id in people]
    sources = []
    for group_id in giving:
        inclusion = state.inclusions.get((project_id, group_id))
        here = inclusion is not None and grant not in state.own_grants(group_id)
        sources.append(
            GrantSource(group_id=group_id, path=_path(state, group_id, direct), here=here)
        )
    return tuple(sources)


def _path(state: PermissionState, giving: GroupId, direct: list[GroupId]) -> tuple[GroupId, ...]:
    """The chain from the giving group down to the person's own group inside it."""
    for start in direct:
        chain = [start]
        current = state.groups.get(start)
        while current is not None and current.id != giving and current.parent_id is not None:
            chain.append(current.parent_id)
            current = state.groups.get(current.parent_id)
        if chain[-1] == giving:
            return tuple(reversed(chain))
    return (giving,)


def _managers(
    state: PermissionState, project_id: ProjectId, user_id: UserId
) -> tuple[GroupId, ...]:
    """The groups of the list that give Manage people and rank above the person's highest."""
    order = scope_list(state, project_id)
    reaching = state.groups_reaching(user_id)
    highest = next((index for index, g in enumerate(order) if g in reaching), len(order))
    manage = Grant(Permission.MANAGE_PEOPLE)
    return tuple(
        group_id
        for index, group_id in enumerate(order)
        if index < highest and manage in state.grants_in(group_id, project_id)
    )


def _revision(state: PermissionState, project_id: ProjectId | None) -> int:
    order = state.orders.get(project_id)
    return order.revision if order is not None else 0
