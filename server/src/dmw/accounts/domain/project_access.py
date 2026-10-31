"""Who holds what in one project, and through what (F133): everyone with a role there, by
their own membership or a group's role, as GitLab's members list shows each member's role
and its source. A pure fold over the project's records; it reads no database.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.accounts.domain.groups import strongest_role, with_inner_groups
from dmw.accounts.domain.projects import ProjectRole, is_last_project_administrator

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.domain.groups import Group, GroupCuration, GroupGrant, GroupMember
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permissions import Action
    from dmw.accounts.domain.projects import CuratorAssignment, Membership
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import ItemKindName
    from dmw.kernel.ids import UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessSource:
    """A group that gives the person a role or curation in the project."""

    group: Group
    role: ProjectRole | None
    curated_kinds: frozenset[ItemKindName]


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonHolding:
    """What one person holds in the project, and where each part comes from."""

    user_id: UserId
    role: ProjectRole
    """The strongest of their own role and their groups' roles."""
    own_role: ProjectRole | None
    """Their own membership's role; None when only groups give them access."""
    sources: tuple[AccessSource, ...]
    """The groups reaching them that give a role or curation here, by name."""
    curated_kinds: frozenset[ItemKindName]
    """Every kind they curate kind-wide, their own and their groups'."""
    single_item_curations: int
    """Their own assignments to single items."""
    last_project_administrator: bool
    """The project's only own project administrator (F12)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonAccess:
    """A person with access, what they hold, and what they may do in the project now, as
    `can` answers: the web app shows it and works out nothing itself."""

    user: User
    holding: PersonHolding
    actions: frozenset[Action]


def project_holdings(  # noqa: PLR0913 - the project's records, by keyword
    *,
    memberships: Iterable[Membership],
    grants: Iterable[GroupGrant],
    curations: Iterable[GroupCuration],
    groups: Mapping[GroupId, Group],
    group_members: Iterable[GroupMember],
    assignments: Iterable[CuratorAssignment],
) -> list[PersonHolding]:
    """Everyone with a role in the project. A group's role and curation reach its members
    and those of the groups inside it; curation without a role grants no access by itself."""
    own = {membership.user_id: membership.role for membership in memberships}
    roles = {grant.group_id: grant.role for grant in grants}
    kinds = {curation.group_id: curation.kinds for curation in curations}
    in_group: dict[GroupId, set[UserId]] = {}
    for member in group_members:
        in_group.setdefault(member.group_id, set()).add(member.user_id)
    sources_of: dict[UserId, list[AccessSource]] = {}
    for group_id in roles.keys() | kinds.keys():
        group = groups.get(group_id)
        if group is None:
            continue
        source = AccessSource(
            group=group, role=roles.get(group_id), curated_kinds=kinds.get(group_id, frozenset())
        )
        for reached in with_inner_groups([group_id], groups):
            for user_id in in_group.get(reached, ()):
                sources_of.setdefault(user_id, []).append(source)
    own_kinds: dict[UserId, set[ItemKindName]] = {}
    single_items: dict[UserId, int] = {}
    for assignment in assignments:
        if assignment.scope.item_id is None:
            own_kinds.setdefault(assignment.user_id, set()).add(assignment.scope.item_kind)
        else:
            single_items[assignment.user_id] = single_items.get(assignment.user_id, 0) + 1
    administrators = sum(role is ProjectRole.PROJECT_ADMINISTRATOR for role in own.values())
    holdings: list[PersonHolding] = []
    for user_id in own.keys() | sources_of.keys():
        sources = _distinct(sources_of.get(user_id, ()))
        role = strongest_role([own.get(user_id), *(source.role for source in sources)])
        if role is None:
            continue
        own_role = own.get(user_id)
        holdings.append(
            PersonHolding(
                user_id=user_id,
                role=role,
                own_role=own_role,
                sources=sources,
                curated_kinds=frozenset(
                    own_kinds.get(user_id, set()).union(
                        *(source.curated_kinds for source in sources)
                    )
                ),
                single_item_curations=single_items.get(user_id, 0),
                last_project_administrator=own_role is not None
                and is_last_project_administrator(own_role, administrators),
            )
        )
    return holdings


def _distinct(sources: Iterable[AccessSource]) -> tuple[AccessSource, ...]:
    """Each group once, by name: one reached through two enclosing groups is one source."""
    seen: dict[GroupId, AccessSource] = {}
    for source in sources:
        seen.setdefault(source.group.id, source)
    return tuple(sorted(seen.values(), key=lambda source: source.group.name.key))
