"""Module A's one-time preparation before its first use (`AccountsModule.ensure_storage_ready`):
indexes, the backfills of older records, the first start's settings, the installation's account
and the move to groups as permission sets (permissions revision 3)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.installation import InstallationService
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_migration import PermissionMigration
    from dmw.accounts.services.project_settings import ProjectSettingsService


@final
class OneTimePreparation:
    """Indexes first (invariant 9), then the permission history of older records, the email
    proof it records and the project lifecycle lines a failed write left out (F121), then the
    first start's installation settings and the rules of projects older than rules (ST-1), then
    the installation's account and the move to groups as permission sets (permissions revision
    3), which refuses to write if anyone's access would change; all once. A failure is tried
    again by the next request."""

    __slots__ = (
        "_done",
        "_history",
        "_installation",
        "_installed",
        "_lock",
        "_permission_migration",
        "_project_settings",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - the steps it runs, by service
        self,
        storage: AccountRecords,
        history: PermissionHistoryService,
        installed: InstalledSettings,
        project_settings: ProjectSettingsService,
        *,
        installation: InstallationService,
        permission_migration: PermissionMigration,
    ) -> None:
        self._storage = storage
        self._history = history
        self._installed = installed
        self._project_settings = project_settings
        self._installation = installation
        self._permission_migration = permission_migration
        self._lock = asyncio.Lock()
        self._done = False

    async def run(self) -> None:
        if self._done:
            return
        async with self._lock:
            # Another request may have finished it while this one waited for the lock.
            if not self._done:
                await self._storage.ensure_ready()
                await self._history.reconstruct_if_empty()
                await self._history.backfill_email_proof()
                await self._history.reconcile_project_lifecycles()
                await self._installed.record_first_start()
                await self._project_settings.record_older_projects()
                await self._installation.account()
                await self._permission_migration.apply()
                self._done = True
