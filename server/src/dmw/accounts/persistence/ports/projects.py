"""Record ports of projects, memberships, curator assignments and groups."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable

    from dmw.accounts.domain.groups import Group, GroupMember
    from dmw.accounts.domain.identifiers import CuratorAssignmentId, GroupId
    from dmw.accounts.domain.project_lifecycle import (
        ProjectDeletion,
        ProjectState,
        ProjectTransition,
    )
    from dmw.accounts.domain.projects import CuratorAssignment, Project
    from dmw.accounts.domain.values import ProjectName
    from dmw.kernel.ids import ProjectId, UserId


class ProjectRecords(Protocol):
    async def insert(self, project: Project) -> bool:
        """True if written; false if its ID is taken."""
        ...

    async def find_by_id(self, project_id: ProjectId) -> Project | None: ...

    async def rename(self, project_id: ProjectId, name: ProjectName) -> Project | None:
        """Rename an active project; None if it was removed meanwhile."""
        ...

    async def list_by_ids(self, project_ids: Iterable[ProjectId] | None) -> list[Project]:
        """Projects in creation order: those in `project_ids`, or all if None."""
        ...

    async def list_in_states(
        self, states: Collection[ProjectState], project_ids: Iterable[ProjectId] | None = None
    ) -> list[Project]:
        """Projects in `states`, in creation order: those in `project_ids`, or all if None."""
        ...

    async def list_with_transitions(self) -> list[Project]:
        """The projects whose lifecycle moved at least once (F121), in creation order."""
        ...

    async def change_state(
        self,
        project_id: ProjectId,
        *,
        expected: ProjectState,
        target: ProjectState,
        deletion: ProjectDeletion | None,
        transition: ProjectTransition,
    ) -> Project | None:
        """Move from `expected` to `target` with `deletion`, keeping `transition` with it, in
        one conditional write; None if the project is not in `expected` now."""
        ...

    async def find_installation_owned(self) -> Project | None:
        """The installation's own project, "DMW", if it has one (ADR-0037 D5)."""
        ...

    async def adopt(self, project_id: ProjectId, name: ProjectName) -> bool:
        """Make the project the installation's own under `name`; who created it stays.
        False if it does not exist. There is only ever one: the store refuses a second."""
        ...

    async def count_created_by(self, user_id: UserId) -> int:
        """The active projects `user_id` created."""
        ...


class MembershipRecords(Protocol):
    """The project roles people held before groups as permission sets, kept as stored."""

    async def delete_all_in(self, project_id: ProjectId) -> int:
        """At the project's purge (F121); the history keeps who held what."""
        ...


class CuratorAssignmentRecords(Protocol):
    async def insert(self, assignment: CuratorAssignment) -> bool:
        """True if written; false if the user already curates exactly this scope."""
        ...

    async def list_for(
        self, project_id: ProjectId, *, user_id: UserId | None = None
    ) -> list[CuratorAssignment]:
        """The project's assignments, or only `user_id`'s."""
        ...

    async def delete(self, project_id: ProjectId, assignment_id: CuratorAssignmentId) -> bool: ...

    async def delete_all_of(self, project_id: ProjectId, user_id: UserId) -> int: ...

    async def delete_all_in(self, project_id: ProjectId) -> int:
        """At the project's purge (F121)."""
        ...


class GroupRecords(Protocol):
    async def insert(self, group: Group) -> bool:
        """True if written; false if its scope has a group of that name."""
        ...

    async def replace(self, group: Group) -> bool:
        """Store a changed name or parent; False if the group is gone. The caller checks
        the name is free in its scope; the store refuses a concurrent clash."""
        ...

    async def find(self, group_id: GroupId) -> Group | None: ...

    async def list_all(self) -> list[Group]: ...

    async def list_installation_groups(self) -> list[Group]: ...

    async def list_project_groups(self, project_id: ProjectId) -> list[Group]: ...

    async def list_by_ids(self, group_ids: Iterable[GroupId]) -> list[Group]: ...

    async def count_inside(self, group_id: GroupId) -> int: ...

    async def delete(self, group_id: GroupId) -> bool: ...


class GroupMemberRecords(Protocol):
    async def insert(self, member: GroupMember) -> bool:
        """True if written; false if the person is in the group already."""
        ...

    async def groups_of(self, user_id: UserId) -> list[GroupId]:
        """The groups the person was put into themselves, not those around them."""
        ...

    async def list_for(self, group_ids: Iterable[GroupId]) -> list[GroupMember]: ...

    async def delete(self, group_id: GroupId, user_id: UserId) -> bool: ...

    async def delete_all_in(self, group_id: GroupId) -> int: ...


class GroupGrantRecords(Protocol):
    """The roles projects gave groups before groups as permission sets, kept as stored."""

    async def delete_all_in(self, project_id: ProjectId) -> int:
        """At the project's purge (F121); the history keeps what groups held."""
        ...


class GroupCurationRecords(Protocol):
    """The kinds projects let groups curate before groups as permission sets, kept as
    stored."""

    async def delete_all_in(self, project_id: ProjectId) -> int:
        """At the project's purge (F121); the history keeps what groups curated."""
        ...
