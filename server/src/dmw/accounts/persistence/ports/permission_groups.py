"""Record ports of groups as permission sets (permissions revision 3): each group's grants,
the installation groups projects include, each scope's order, and the migration's record."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.permission_migration import MigrationReport
    from dmw.accounts.domain.permission_state import GroupInclusion, GroupOrder, GroupPermissions


class GroupPermissionsRecords(Protocol):
    async def insert(self, permissions: GroupPermissions) -> bool:
        """True if written; false if the group has its record already."""
        ...

    async def list_all(self) -> list[GroupPermissions]: ...


class GroupInclusionRecords(Protocol):
    async def insert(self, inclusion: GroupInclusion) -> bool:
        """True if written; false if the project includes the group already."""
        ...

    async def list_all(self) -> list[GroupInclusion]: ...


class GroupOrderRecords(Protocol):
    async def insert(self, order: GroupOrder) -> bool:
        """True if written; false if the scope has its order already."""
        ...

    async def list_all(self) -> list[GroupOrder]: ...


class PermissionMigrationRecordsPort(Protocol):
    async def applied(self, name: str) -> MigrationReport | None:
        """The report of the migration if it ran to its end."""
        ...

    async def mark_applied(self, name: str, report: MigrationReport, *, at: datetime) -> bool:
        """True if this run marked it; false if one did before."""
        ...
