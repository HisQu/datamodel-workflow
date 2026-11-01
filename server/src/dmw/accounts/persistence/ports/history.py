"""Record port of the permission history (accounts.md ST-1): the projects' grants,
revocations and rule changes, the installation's settings and accounts' state changes, in
one append-only history. Nothing updates or deletes it."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.installation_settings import InstallationSettingsRecord
    from dmw.accounts.domain.permission_history import AccountStateChange, PermissionEvent
    from dmw.accounts.domain.project_settings import ProjectSettings
    from dmw.kernel.ids import ProjectId, UserId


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

    async def is_empty(self) -> bool: ...

    async def insert_account_event(self, change: AccountStateChange) -> None:
        """Append; a second change with the same ID is an internal error."""
        ...

    async def account_history(self, *, limit: int) -> list[AccountStateChange]:
        """The newest `limit` account state changes, oldest first."""
        ...

    async def email_verification_evidence(self) -> set[UserId]:
        """Accounts that verified their own email: old self-verification transitions,
        excluding an administrator's approval without proof. No account state alone counts
        as email proof."""
        ...
