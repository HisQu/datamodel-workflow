"""Module A's one-time preparation before its first use (`AccountsModule.ensure_storage_ready`):
indexes, the refusal of a database that never moved to groups as permission sets, the repair of
history lines a failed write left out, the first start's settings, the installation's account and
its groups."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.installation import InstallationService
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_groups.installation_start import InstallationStart
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.project_settings import ProjectSettingsService


@final
class OneTimePreparation:
    """Indexes first (invariant 9), then the refusal of a database from before groups as
    permission sets that never moved (permissions revision 3), before anything is written; then
    the project lifecycle lines a failed write left out (F121), then the first start's
    installation settings and the first rules of projects that have none (ST-1), then the
    installation's account and, at a first start, its groups; all once. A failure is tried
    again by the next request. Every database the refusal lets through either moved under
    7957a4150, whose start reconstructed the history of older records and backfilled their
    email proof before the move, or holds no one's work yet: neither runs here any more."""

    __slots__ = (
        "_done",
        "_history",
        "_installation",
        "_installed",
        "_lock",
        "_project_settings",
        "_start",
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
        start: InstallationStart,
    ) -> None:
        self._storage = storage
        self._history = history
        self._installed = installed
        self._project_settings = project_settings
        self._installation = installation
        self._start = start
        self._lock = asyncio.Lock()
        self._done = False

    async def run(self) -> None:
        if self._done:
            return
        async with self._lock:
            # Another request may have finished it while this one waited for the lock.
            if not self._done:
                await self._storage.ensure_ready()
                await self._start.refuse_unmoved()
                await self._history.reconcile_project_lifecycles()
                await self._installed.record_first_start()
                await self._project_settings.record_older_projects()
                installation = await self._installation.account()
                await self._start.make_on_first_start(installation.id)
                self._done = True
