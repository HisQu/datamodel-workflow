"""Record port of the permission history (accounts.md ST-1): the projects' grants,
revocations and rule changes, the installation's settings and accounts' state changes, in
one append-only history. Nothing updates or deletes it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Collection
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId, PermissionEventId
    from dmw.accounts.domain.installation_settings import InstallationSettingsRecord
    from dmw.accounts.domain.permission_history import AccountStateChange, PermissionEvent
    from dmw.accounts.domain.project_settings import ProjectSettings
    from dmw.kernel.ids import ProjectId


class PermissionEventRecords(Protocol):
    async def insert(self, event: PermissionEvent) -> None:
        """Append; a second event with the same ID is an internal error."""
        ...

    async def insert_once(self, event: PermissionEvent) -> bool:
        """Insert an event with a derived identifier; False if it is recorded already."""
        ...

    async def installation_group_events(self) -> list[PermissionEvent]:
        """The changes of installation groups themselves, which every project sees."""
        ...

    async def list_for(self, project_id: ProjectId, *, limit: int | None) -> list[PermissionEvent]:
        """The project's events in recorded order; with `limit`, the newest that many."""
        ...

    async def lifecycle_records(self, project_id: ProjectId) -> list[PermissionEvent]:
        """The project's deletions, restores and purges (F121) in recorded order."""
        ...

    async def settings_records(self, project_id: ProjectId) -> list[PermissionEvent]:
        """The project's rule records (ST-1) in recorded order: its history."""
        ...

    async def settings_record_before(
        self, project_id: ProjectId, before: PermissionEventId
    ) -> PermissionEvent | None:
        """The project's last rule record recorded before `before`: the rules in force before
        it. None before the project's first. Reads that one record."""
        ...

    async def group_name_at(
        self, project_id: ProjectId, group_id: GroupId, *, through: PermissionEventId
    ) -> str | None:
        """The last name the project's events recorded for the group, up to and including
        `through`; an event that recorded none (a join link revoked once its group was gone)
        leaves it. None where no event of the project named it. Reads one event through an
        index, however many the group has."""
        ...

    async def removals(
        self, project_id: ProjectId | None, group_ids: Collection[GroupId]
    ) -> dict[GroupId, PermissionEventId]:
        """Each of `group_ids` the scope's events record as removed, with its removal event, for
        the history: there a removal is final, whatever is recorded for the group after it (Sol,
        18 Nov). Whether a group exists now is its row. Scans the scope's removal events through
        an index, which are few, never its history."""
        ...

    async def settings_in_force(
        self, project_id: ProjectId, at: datetime
    ) -> ProjectSettings | None:
        """The project's rules as of `at`: those of its last record, in recorded order, made
        at or before `at`, as `project_settings_at` folds the history. None before its first
        record. Reads that one record, not the history."""
        ...

    async def insert_installation_settings(self, record: InstallationSettingsRecord) -> None:
        """Append, after every record before it."""
        ...

    async def installation_settings_records(
        self, *, limit: int | None
    ) -> list[InstallationSettingsRecord]:
        """The installation's settings records, oldest first; with `limit`, the newest."""
        ...

    async def insert_account_event(self, change: AccountStateChange) -> None:
        """Append; a second change with the same ID is an internal error."""
        ...

    async def account_history(self, *, limit: int) -> list[AccountStateChange]:
        """The newest `limit` account state changes, oldest first."""
        ...
