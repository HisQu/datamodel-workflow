"""Permission groups (F18, built provisionally, awaiting acceptance): people are put into a
group once, and a project gives the group a role, as GitHub teams and GitLab groups do.

An **installation group** is set up by administrators and may sit inside another
installation group; a **project group** belongs to one project and nests in nothing. A
member of a group is a member of every group above it, so a grant to a group reaches the
groups inside it too. In a project a person holds the strongest role that their own
membership or any of their groups is given (`strongest_role`). The merge rules follow that
role (ADR-0028); curation stays per person. Groups read no database and no clock here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Self, override

from dmw.accounts.domain.projects import ProjectRole
from dmw.accounts.domain.values import invalid_value

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.kernel.ids import ProjectId, UserId

GROUP_NAME_MAXIMUM_LENGTH: Final = 100

_ROLE_STRENGTH: Final = (
    ProjectRole.READER,
    ProjectRole.CONTRIBUTOR,
    ProjectRole.PROJECT_ADMINISTRATOR,
)


@dataclass(frozen=True, slots=True)
class GroupName:
    text: str

    def __post_init__(self) -> None:
        if self.text != self.text.strip() or not 1 <= len(self.text) <= GROUP_NAME_MAXIMUM_LENGTH:
            raise invalid_value(
                field="name",
                rule="group_name",
                message=f"A group's name has 1 to {GROUP_NAME_MAXIMUM_LENGTH} characters and "
                "no spaces at either end.",
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text.strip())

    @property
    def key(self) -> str:
        """What two names may not share in one scope: names differing only in case clash."""
        return self.text.casefold()

    @override
    def __str__(self) -> str:
        return self.text


@dataclass(frozen=True, slots=True, kw_only=True)
class Group:
    id: GroupId
    name: GroupName
    project_id: ProjectId | None
    """The project a project group belongs to; None for an installation group."""
    parent_id: GroupId | None
    """The installation group it sits in; always None for a project group."""
    created_by: UserId
    created_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupMember:
    group_id: GroupId
    user_id: UserId
    added_by: UserId
    added_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupGrant:
    """A project gives a group a role: every member of it, and of the groups inside it."""

    project_id: ProjectId
    group_id: GroupId
    role: ProjectRole
    granted_by: UserId
    granted_at: datetime


def strongest_role(roles: Iterable[ProjectRole | None]) -> ProjectRole | None:
    """The strongest of the roles held; None when none is."""
    held = [role for role in roles if role is not None]
    return max(held, key=_ROLE_STRENGTH.index) if held else None


def with_enclosing_groups(
    group_ids: Iterable[GroupId], groups: Mapping[GroupId, Group]
) -> frozenset[GroupId]:
    """The groups and every group they sit in: a member of a group is a member of those."""
    found: set[GroupId] = set()
    pending = list(group_ids)
    while pending:
        group_id = pending.pop()
        if group_id in found:
            continue
        found.add(group_id)
        group = groups.get(group_id)
        if group is not None and group.parent_id is not None:
            pending.append(group.parent_id)
    return frozenset(found)


def with_inner_groups(
    group_ids: Iterable[GroupId], groups: Mapping[GroupId, Group]
) -> frozenset[GroupId]:
    """The groups and every group inside them: a grant to a group reaches those."""
    children: dict[GroupId, list[GroupId]] = {}
    for group in groups.values():
        if group.parent_id is not None:
            children.setdefault(group.parent_id, []).append(group.id)
    found: set[GroupId] = set()
    pending = list(group_ids)
    while pending:
        group_id = pending.pop()
        if group_id not in found:
            found.add(group_id)
            pending.extend(children.get(group_id, ()))
    return frozenset(found)


def check_parent(group: Group, parent: Group | None, groups: Mapping[GroupId, Group]) -> None:
    """Refuse a parent that is not an installation group, or one inside `group` itself."""
    if parent is None:
        return
    if group.project_id is not None or parent.project_id is not None:
        raise invalid_value(
            field="parent_id",
            rule="installation_groups_nest",
            message="Only installation groups sit inside one another.",
        )
    if parent.id in with_inner_groups([group.id], groups):
        raise invalid_value(
            field="parent_id",
            rule="no_cycle",
            message="A group cannot sit inside itself or inside a group it contains.",
        )


def check_approvable(group_ids: Iterable[GroupId], found: Mapping[GroupId, Group]) -> None:
    """Refuse approving for the server's keys a group that does not exist or is a project's:
    account administrators approve installation groups, whose members they keep (Q-SK-1)."""
    for group_id in group_ids:
        group = found.get(group_id)
        if group is None or group.project_id is not None:
            raise invalid_value(
                field="server_key_groups",
                rule="installation_group",
                message="Only installation groups can be approved for the server's keys.",
            )


def check_approved(named: frozenset[GroupId], approved: frozenset[GroupId]) -> None:
    """Refuse naming for the server's keys a group account administrators did not approve."""
    if not named <= approved:
        raise invalid_value(
            field="server_key_groups",
            rule="approved_group",
            message="Only groups an account administrator approved for the server's keys "
            "can be named; ask one to approve the group in the installation's settings.",
        )


def check_grantable(group: Group, project_id: ProjectId) -> None:
    """A project group is given roles in its own project only."""
    if group.project_id is not None and group.project_id != project_id:
        raise invalid_value(
            field="group_id",
            rule="project_group_elsewhere",
            message="A project's own group can be given a role in that project only.",
        )
