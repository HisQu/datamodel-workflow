"""Record ports of groups as permission sets (permissions revision 3): each group's grants,
the installation groups projects include, each scope's order, and the migration's record."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_migration import MigrationReport
    from dmw.accounts.domain.permission_sets import Grant, GrantSet, Override
    from dmw.accounts.domain.permission_state import GroupInclusion, GroupOrder, GroupPermissions
    from dmw.kernel.ids import ProjectId, UserId


class GroupPermissionsRecords(Protocol):
    async def insert(self, permissions: GroupPermissions) -> bool:
        """True if written; false if the group has its record already."""
        ...

    async def set_grants(
        self, group_id: GroupId, grants: GrantSet, *, changed_by: UserId, changed_at: datetime
    ) -> bool:
        """Store the group's new set; False if it has no record."""
        ...

    async def list_all(self) -> list[GroupPermissions]: ...

    async def list_for(self, group_ids: Iterable[GroupId]) -> list[GroupPermissions]: ...

    async def delete(self, group_id: GroupId) -> bool: ...

    async def delete_all_in(self, project_id: ProjectId) -> int: ...


class GroupInclusionRecords(Protocol):
    async def insert(self, inclusion: GroupInclusion) -> bool:
        """True if written; false if the project includes the group already."""
        ...

    async def set_overrides(
        self, project_id: ProjectId, group_id: GroupId, overrides: Mapping[Grant, Override]
    ) -> bool:
        """Store the project's overrides of the group; False if it doesn't include it."""
        ...

    async def list_all(self) -> list[GroupInclusion]: ...

    async def list_for_project(self, project_id: ProjectId) -> list[GroupInclusion]: ...

    async def list_for_groups(
        self, project_id: ProjectId, group_ids: Iterable[GroupId]
    ) -> list[GroupInclusion]:
        """The project's inclusions of these groups."""
        ...

    async def list_of_groups(self, group_ids: Iterable[GroupId]) -> list[GroupInclusion]:
        """Every project's inclusions of these groups."""
        ...

    async def delete(self, project_id: ProjectId, group_id: GroupId) -> bool: ...

    async def delete_all_of(self, group_id: GroupId) -> int:
        """Every project's inclusion of the group, when it is removed."""
        ...

    async def delete_all_in(self, project_id: ProjectId) -> int: ...


class GroupOrderRecords(Protocol):
    async def insert(self, order: GroupOrder) -> bool:
        """True if written; false if the scope has its order already."""
        ...

    async def replace(self, order: GroupOrder) -> bool:
        """Store the new list if the scope is still at the revision before `order`'s."""
        ...

    async def find(self, project_id: ProjectId | None) -> GroupOrder | None: ...

    async def list_all(self) -> list[GroupOrder]: ...

    async def delete(self, project_id: ProjectId) -> bool: ...


class PermissionMigrationRecordsPort(Protocol):
    async def applied(self, name: str) -> MigrationReport | None:
        """The report of the migration if it ran to its end."""
        ...

    async def applied_at(self, name: str) -> datetime | None:
        """When the migration ran to its end; None if it hasn't."""
        ...

    async def mark_applied(self, name: str, report: MigrationReport, *, at: datetime) -> bool:
        """True if this run marked it; false if one did before."""
        ...
