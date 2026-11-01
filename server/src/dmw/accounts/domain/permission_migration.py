"""From roles to groups as permission sets (permissions revision 3, R3-6; accepted by Johannes
on 1 Nov 2026): every grant of today's records, mapped so that nobody gains or loses a thing.

`migrate` is pure: today's records in, the new state out. Every record it makes has an
identifier derived from what it stands for, so writing the result twice writes nothing twice.

The mapping, each part exact:

- A membership puts its person in the project's starter group of that role. The roles nest,
  so the union of presets equals the strongest role (`ROLE_PRESETS`).
- Kind-wide curation of every kind puts its person in Curators; of some kinds, in a group
  curating exactly those. Curation of one item stays an item curator.
- A group's role and curation become a project group's grants, or the "on here" overrides of
  an installation group the project now includes.
- Release roles that are closed upwards (with every stronger role) become Releases on the
  groups holding those roles. Other sets can't be a union of groups: today's releasers are
  kept in a group of their own, and the report names the project.
- A project's server-key groups, as far as the installation approved them, get "Run agents on
  the server's API keys" switched on there.
- Account administrators join the installation's Administrators; "members create projects"
  becomes Everyone's "Create projects".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.groups import strongest_role, with_enclosing_groups
from dmw.accounts.domain.permission_mapping import (
    legacy_part,
    made_group,
    starter_group,
    upward_closed,
    with_group_part,
    with_kind_curations,
)
from dmw.accounts.domain.permission_sets import (
    INSTALLATION_PERMISSIONS,
    ROLE_PRESETS,
    STARTER_GROUP_NAMES,
    STARTER_GROUP_OF_ROLE,
    Permission,
    SystemGroup,
    curating,
    grants_of,
)
from dmw.accounts.domain.permission_state import GroupOrder, GroupPermissions, PermissionState
from dmw.accounts.domain.users import AccountRole

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.accounts.domain.groups import Group, GroupCuration, GroupGrant, GroupMember
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permission_sets import GrantSet
    from dmw.accounts.domain.project_settings import ProjectSettings
    from dmw.accounts.domain.projects import (
        CurationScope,
        CuratorAssignment,
        Membership,
        Project,
        ProjectRole,
    )
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import ItemKindName
    from dmw.kernel.ids import ProjectId, UserId

_STARTERS: Final = (
    SystemGroup.PROJECT_ADMINISTRATORS,
    SystemGroup.CURATORS,
    SystemGroup.CONTRIBUTORS,
    SystemGroup.READERS,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class LegacyPermissions:
    """Today's records that decide who may do what."""

    users: tuple[User, ...]
    projects: tuple[Project, ...]
    memberships: tuple[Membership, ...]
    curator_assignments: tuple[CuratorAssignment, ...]
    groups: tuple[Group, ...]
    group_members: tuple[GroupMember, ...]
    group_grants: tuple[GroupGrant, ...]
    group_curations: tuple[GroupCuration, ...]
    rules: Mapping[ProjectId, ProjectSettings]
    installation: InstallationSettings
    curatable_kinds: frozenset[ItemKindName]


@dataclass(frozen=True, slots=True, kw_only=True)
class MigrationReport:
    """What the migration did that a reader should know."""

    projects: int
    release_snapshots: tuple[ProjectId, ...]
    """Projects whose release roles weren't closed upwards: their releasers now sit in a group
    of their own, and new members no longer gain Releases by their role."""
    renamed_groups: tuple[GroupId, ...]
    """Groups DMW made whose name was taken in their scope, so they carry a number."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MigratedPermissions:
    state: PermissionState
    report: MigrationReport


def migrate(legacy: LegacyPermissions, *, actor: UserId, at: datetime) -> MigratedPermissions:
    """The new state for today's records. `actor` and `at` sign the records it makes."""
    state = _installation(_state_of(legacy), legacy, actor=actor, at=at)
    renamed: list[GroupId] = []
    snapshots: list[ProjectId] = []
    for project in sorted(legacy.projects, key=lambda project: str(project.id)):
        state, project_renamed, snapshot = _project(state, legacy, project, actor=actor, at=at)
        renamed += project_renamed
        if snapshot:
            snapshots.append(project.id)
    return MigratedPermissions(
        state=state,
        report=MigrationReport(
            projects=len(legacy.projects),
            release_snapshots=tuple(snapshots),
            renamed_groups=tuple(renamed),
        ),
    )


# ---------------------------------------------------------------- the mapping


def _state_of(legacy: LegacyPermissions) -> PermissionState:
    members: dict[GroupId, frozenset[UserId]] = {group.id: frozenset() for group in legacy.groups}
    for member in legacy.group_members:
        members[member.group_id] = members.get(member.group_id, frozenset()) | {member.user_id}
    return PermissionState(
        groups={group.id: group for group in legacy.groups},
        permissions={
            group.id: GroupPermissions(
                group_id=group.id,
                project_id=group.project_id,
                system=None,
                grants=frozenset(),
                changed_by=group.created_by,
                changed_at=group.created_at,
            )
            for group in legacy.groups
        },
        members=members,
        inclusions={},
        orders={},
    )


def _installation(
    state: PermissionState, legacy: LegacyPermissions, *, actor: UserId, at: datetime
) -> PermissionState:
    state, administrators, _ = made_group(
        state,
        seed="installation/administrators",
        name=STARTER_GROUP_NAMES[SystemGroup.ADMINISTRATORS],
        project_id=None,
        system=SystemGroup.ADMINISTRATORS,
        grants=grants_of(*INSTALLATION_PERMISSIONS),
        actor=actor,
        at=at,
    )
    state = state.with_members(
        administrators,
        (user.id for user in legacy.users if user.account_role is AccountRole.ADMINISTRATOR),
    )
    state, everyone, _ = made_group(
        state,
        seed="installation/everyone",
        name=STARTER_GROUP_NAMES[SystemGroup.EVERYONE],
        project_id=None,
        system=SystemGroup.EVERYONE,
        grants=grants_of(Permission.CREATE_PROJECTS)
        if legacy.installation.members_create_projects
        else frozenset(),
        actor=actor,
        at=at,
    )
    own = _tree_order(
        [
            group
            for group in legacy.groups
            if group.project_id is None and group.id not in {administrators, everyone}
        ]
    )
    return state.with_order(
        GroupOrder(project_id=None, group_ids=(administrators, *own, everyone), revision=1)
    )


def _project(
    state: PermissionState,
    legacy: LegacyPermissions,
    project: Project,
    *,
    actor: UserId,
    at: datetime,
) -> tuple[PermissionState, list[GroupId], bool]:
    """The project's starter groups, its people, its groups' parts, its releasers if needed,
    and its order. Returns whether its releasers had to be kept in a group of their own."""
    rules = legacy.rules[project.id]
    release_roles = rules.release_roles
    closed = upward_closed(release_roles)
    renamed: list[GroupId] = []
    for system in _STARTERS:
        grants = _starter_grants(
            system, release_roles, closed=closed, curatable_kinds=legacy.curatable_kinds
        )
        state, group_id, was_renamed = made_group(
            state,
            seed=f"{project.id}/{system.value}",
            name=STARTER_GROUP_NAMES[system],
            project_id=project.id,
            system=system,
            grants=grants,
            actor=actor,
            at=at,
        )
        if was_renamed:
            renamed.append(group_id)
    for membership in legacy.memberships:
        if membership.project_id == project.id:
            state = state.with_member(
                starter_group(state, project.id, membership.role), membership.user_id
            )
    state = _curations(state, legacy, project.id, actor=actor, at=at)
    state = _group_parts(state, legacy, project.id, actor=actor, at=at)
    if not closed and release_roles:
        state, releases, was_renamed = made_group(
            state,
            seed=f"{project.id}/releases",
            name="Releases",
            project_id=project.id,
            system=None,
            grants=grants_of(Permission.RELEASE),
            actor=actor,
            at=at,
        )
        state = state.with_members(releases, _releasers(legacy, project.id, release_roles))
        if was_renamed:
            renamed.append(releases)
    state = state.with_order(_project_order(state, project.id))
    return state, renamed, not closed and bool(release_roles)


def _starter_grants(
    system: SystemGroup,
    release_roles: frozenset[ProjectRole],
    *,
    closed: bool,
    curatable_kinds: frozenset[ItemKindName],
) -> GrantSet:
    if system is SystemGroup.CURATORS:
        return curating(curatable_kinds)
    role = next(role for role, starter in STARTER_GROUP_OF_ROLE.items() if starter is system)
    releases = grants_of(Permission.RELEASE) if closed and role in release_roles else frozenset()
    return ROLE_PRESETS[role] | releases


def _curations(
    state: PermissionState,
    legacy: LegacyPermissions,
    project_id: ProjectId,
    *,
    actor: UserId,
    at: datetime,
) -> PermissionState:
    kind_wide: dict[UserId, set[ItemKindName]] = {}
    items: dict[UserId, set[CurationScope]] = {}
    for assignment in legacy.curator_assignments:
        if assignment.project_id != project_id:
            continue
        if assignment.scope.item_id is None:
            kind_wide.setdefault(assignment.user_id, set()).add(assignment.scope.item_kind)
        else:
            items.setdefault(assignment.user_id, set()).add(assignment.scope)
    for user_id in sorted(kind_wide, key=str):
        state = with_kind_curations(
            state,
            project_id,
            user_id,
            frozenset(kind_wide[user_id]),
            curatable_kinds=legacy.curatable_kinds,
            actor=actor,
            at=at,
        )
    for user_id, scopes in items.items():
        state = state.with_item_curations(project_id, user_id, frozenset(scopes))
    return state


def _group_parts(
    state: PermissionState,
    legacy: LegacyPermissions,
    project_id: ProjectId,
    *,
    actor: UserId,
    at: datetime,
) -> PermissionState:
    rules = legacy.rules[project_id]
    approved = legacy.installation.server_key_groups
    roles = {
        grant.group_id: grant.role
        for grant in legacy.group_grants
        if grant.project_id == project_id
    }
    kinds = {
        curation.group_id: curation.kinds
        for curation in legacy.group_curations
        if curation.project_id == project_id
    }
    keyed = {
        group_id
        for group_id in rules.server_key_groups & approved
        if (group := state.groups.get(group_id)) is not None and group.project_id is None
    }
    for group_id in sorted(set(roles) | set(kinds) | keyed, key=str):
        group = state.groups.get(group_id)
        if group is None or group.project_id not in {None, project_id}:
            continue
        part = legacy_part(
            roles.get(group_id),
            kinds.get(group_id, frozenset()),
            release_roles=rules.release_roles,
            server_keys=group_id in keyed,
        )
        state = with_group_part(state, project_id, group_id, part, actor=actor, at=at)
    return state


def _releasers(
    legacy: LegacyPermissions, project_id: ProjectId, release_roles: frozenset[ProjectRole]
) -> frozenset[UserId]:
    """Who may make releases today, by their strongest role: own or through a group."""
    installation_groups = {group.id: group for group in legacy.groups if group.project_id is None}
    direct: dict[UserId, list[GroupId]] = {}
    for member in legacy.group_members:
        direct.setdefault(member.user_id, []).append(member.group_id)
    grants = {
        grant.group_id: grant.role
        for grant in legacy.group_grants
        if grant.project_id == project_id
    }
    own = {
        membership.user_id: membership.role
        for membership in legacy.memberships
        if membership.project_id == project_id
    }
    people = set(own) | set(direct)
    releasers: set[UserId] = set()
    for user_id in people:
        reaching = with_enclosing_groups(direct.get(user_id, []), installation_groups)
        role = strongest_role([own.get(user_id), *(grants.get(group_id) for group_id in reaching)])
        if role is not None and role in release_roles:
            releasers.add(user_id)
    return frozenset(releasers)


def _project_order(state: PermissionState, project_id: ProjectId) -> GroupOrder:
    """Administrators on top, then the curator groups, then the project's own groups and the
    included ones, then Contributors and Readers."""

    def system(kind: SystemGroup) -> list[GroupId]:
        group_id = state.system_group(kind, project_id)
        return [] if group_id is None else [group_id]

    starters = {state.system_group(kind, project_id) for kind in _STARTERS}
    own = sorted(
        (
            group
            for group in state.groups.values()
            if group.project_id == project_id and group.id not in starters
        ),
        key=lambda group: (group.created_at, str(group.id)),
    )
    included = sorted(
        (group_id for (included_in, group_id) in state.inclusions if included_in == project_id),
        key=lambda group_id: state.groups[group_id].name.key,
    )
    return GroupOrder(
        project_id=project_id,
        group_ids=(
            *system(SystemGroup.PROJECT_ADMINISTRATORS),
            *system(SystemGroup.CURATORS),
            *(group.id for group in own),
            *included,
            *system(SystemGroup.CONTRIBUTORS),
            *system(SystemGroup.READERS),
        ),
        revision=1,
    )


def _tree_order(groups: list[Group]) -> list[GroupId]:
    """Parents before their children, siblings by age."""
    children: dict[GroupId | None, list[Group]] = {}
    for group in groups:
        children.setdefault(group.parent_id, []).append(group)
    order: list[GroupId] = []

    def visit(parent: GroupId | None) -> None:
        for group in sorted(
            children.get(parent, []), key=lambda group: (group.created_at, str(group.id))
        ):
            order.append(group.id)
            visit(group.id)

    visit(None)
    known = set(order)
    order += [group.id for group in groups if group.id not in known]  # parents outside the list
    return order
