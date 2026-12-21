"""The stored model of permissions revision 3 as one value, and what a person holds in it
(accounts.md "Groups as permission sets"; accepted by Johannes on 1 Nov 2026).

Groups keep their records (`Group`); each also has its grants and, for groups DMW keeps, its
system role (`GroupPermissions`). A project **includes** an installation group, with
overrides of single grants there (`Override`, PD-3 (b)). Each scope orders its groups in one
list (`GroupOrder`), which decides who manages whom only. Item curators stay one person on
one item (FR-ACCESS-3). Everyone's membership is implicit: every account is in it.

A person holds, in a project, the project grants of each group that reaches them there: a
group of that project, or an installation group the project includes, as overridden there.
Membership passes outwards: a member of a group inside another is a member of that one too
(GR-2). Nothing here reads a database or a clock.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from dmw.accounts.domain.groups import with_enclosing_groups, with_inner_groups
from dmw.accounts.domain.permission_sets import (
    PROJECT_GROUP_GRANTS,
    SystemGroup,
    granted_here,
    installation_grants,
    project_grants,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import Grant, GrantSet, Override
    from dmw.accounts.domain.projects import CurationScope
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupPermissions:
    """A group's grants, and which of DMW's own groups it is."""

    group_id: GroupId
    project_id: ProjectId | None
    system: SystemGroup | None
    grants: GrantSet
    changed_by: UserId
    changed_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupInclusion:
    """A project includes an installation group: its project grants apply there, as
    overridden there."""

    project_id: ProjectId
    group_id: GroupId
    overrides: Mapping[Grant, Override]
    included_by: UserId
    included_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupOrder:
    """The order of one scope's list, first on top. `project_id` None: the installation's."""

    project_id: ProjectId | None
    group_ids: tuple[GroupId, ...]
    revision: int


@dataclass(frozen=True, slots=True)
class Holding:
    """What one group gives one person in one scope."""

    group_id: GroupId
    grants: GrantSet


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectHoldings:
    """Everything a person holds in one project: through groups, and as item curators."""

    holdings: tuple[Holding, ...]
    item_curations: frozenset[CurationScope]

    def holders(self, grant: Grant) -> tuple[GroupId, ...]:
        """The groups that give `grant`."""
        return tuple(holding.group_id for holding in self.holdings if grant in holding.grants)


@dataclass(frozen=True, slots=True, kw_only=True)
class PermissionState:
    """Every group, its grants and members, every inclusion, order and item curator."""

    groups: Mapping[GroupId, Group]
    permissions: Mapping[GroupId, GroupPermissions]
    members: Mapping[GroupId, frozenset[UserId]]
    inclusions: Mapping[tuple[ProjectId, GroupId], GroupInclusion]
    orders: Mapping[ProjectId | None, GroupOrder]
    item_curations: Mapping[tuple[ProjectId, UserId], frozenset[CurationScope]] = field(
        default_factory=dict
    )
    project_groups_view: bool = True
    """Whether a project's groups give View there (PRV-173); false only for history before
    the installation first ran with it."""

    def system_group(
        self, system: SystemGroup, project_id: ProjectId | None = None
    ) -> GroupId | None:
        """The group that is `system` in that scope, if there is one."""
        for group_id, permissions in self.permissions.items():
            if permissions.system is system and permissions.project_id == project_id:
                return group_id
        return None

    def groups_reaching(self, user_id: UserId) -> frozenset[GroupId]:
        """The person's groups, the installation groups around them, and Everyone."""
        direct = [group_id for group_id, people in self.members.items() if user_id in people]
        installation = {
            group_id: group for group_id, group in self.groups.items() if group.project_id is None
        }
        reaching = set(with_enclosing_groups(direct, installation))
        everyone = self.system_group(SystemGroup.EVERYONE)
        if everyone is not None:
            reaching.add(everyone)
        return frozenset(reaching)

    def is_administrator(self, user_id: UserId) -> bool:
        administrators = self.system_group(SystemGroup.ADMINISTRATORS)
        return administrators is not None and administrators in self.groups_reaching(user_id)

    def installation_holdings(self, user_id: UserId) -> tuple[Holding, ...]:
        """What the person's installation groups give them in the installation."""
        return tuple(
            Holding(group_id, grants)
            for group_id in sorted(self.groups_reaching(user_id), key=str)
            if (group := self.groups.get(group_id)) is not None
            and group.project_id is None
            and (grants := installation_grants(self.own_grants(group_id)))
        )

    def project_holdings(self, user_id: UserId, project_id: ProjectId) -> ProjectHoldings:
        """What reaches the person in the project, group by group."""
        holdings: list[Holding] = []
        for group_id in sorted(self.groups_reaching(user_id), key=str):
            grants = self.grants_in(group_id, project_id)
            if grants:
                holdings.append(Holding(group_id, grants))
        return ProjectHoldings(
            holdings=tuple(holdings),
            item_curations=self.item_curations.get((project_id, user_id), frozenset()),
        )

    def grants_in(self, group_id: GroupId, project_id: ProjectId) -> GrantSet:
        """What the group gives in the project: a project group in its own project, View
        always (PRV-173); an installation group where it is included, as included; otherwise
        nothing."""
        group = self.groups.get(group_id)
        if group is None:
            return frozenset()
        if group.project_id == project_id:
            implied = PROJECT_GROUP_GRANTS if self.project_groups_view else frozenset()
            return project_grants(self.own_grants(group_id)) | implied
        inclusion = self.inclusions.get((project_id, group_id))
        if group.project_id is None and inclusion is not None:
            return project_grants(granted_here(self.own_grants(group_id), inclusion.overrides))
        return frozenset()

    def people_in(self, group_id: GroupId) -> frozenset[UserId]:
        """Its members and the members of every group inside it."""
        return frozenset(
            person
            for member_group in with_inner_groups((group_id,), self.groups)
            for person in self.members.get(member_group, ())
        )

    def own_grants(self, group_id: GroupId) -> GrantSet:
        """The group's own set, before any project's overrides."""
        permissions = self.permissions.get(group_id)
        return permissions.grants if permissions is not None else frozenset()

    # ---------------------------------------------------------------- changes

    def with_group(self, group: Group, permissions: GroupPermissions) -> PermissionState:
        return replace(
            self,
            groups={**self.groups, group.id: group},
            permissions={**self.permissions, group.id: permissions},
            members={**self.members, group.id: self.members.get(group.id, frozenset())},
        )

    def with_grants(self, group_id: GroupId, grants: GrantSet) -> PermissionState:
        return replace(
            self,
            permissions={
                **self.permissions,
                group_id: replace(self.permissions[group_id], grants=grants),
            },
        )

    def with_members(self, group_id: GroupId, people: Iterable[UserId]) -> PermissionState:
        return replace(self, members={**self.members, group_id: frozenset(people)})

    def with_member(self, group_id: GroupId, user_id: UserId) -> PermissionState:
        return self.with_members(group_id, self.members.get(group_id, frozenset()) | {user_id})

    def without_member(self, group_id: GroupId, user_id: UserId) -> PermissionState:
        return self.with_members(group_id, self.members.get(group_id, frozenset()) - {user_id})

    def with_inclusion(self, inclusion: GroupInclusion) -> PermissionState:
        key = (inclusion.project_id, inclusion.group_id)
        return replace(self, inclusions={**self.inclusions, key: inclusion})

    def without_inclusion(self, project_id: ProjectId, group_id: GroupId) -> PermissionState:
        inclusions = dict(self.inclusions)
        inclusions.pop((project_id, group_id), None)
        return replace(self, inclusions=inclusions)

    def with_order(self, order: GroupOrder) -> PermissionState:
        return replace(self, orders={**self.orders, order.project_id: order})

    def with_item_curations(
        self, project_id: ProjectId, user_id: UserId, scopes: frozenset[CurationScope]
    ) -> PermissionState:
        return replace(self, item_curations={**self.item_curations, (project_id, user_id): scopes})
