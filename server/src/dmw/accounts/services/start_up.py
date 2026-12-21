"""Module A's one-time preparation before its first use (`AccountsModule.ensure_storage_ready`):
indexes, the refusal of a database that never moved to groups as permission sets, the repair of
history lines a failed write left out, the first start's settings, the installation's account and
its groups, the permission defaults of 25 Nov for existing projects, See others' Runs for
existing groups, and the mark of when project groups first gave View (PRV-173)."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.installation import InstallationService
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_defaults_update import PermissionDefaultsUpdate
    from dmw.accounts.services.permission_groups.installation_start import InstallationStart
    from dmw.accounts.services.permission_groups.see_others_runs_update import (
        SeeOthersRunsUpdate,
    )
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.project_settings import ProjectSettingsService


@final
class OneTimePreparation:
    """Indexes first (invariant 9), then the refusal of a database from before groups as
    permission sets that never moved (permissions revision 3), before anything is written; then
    the project lifecycle lines a failed write left out (F121), then the first start's
    installation settings and the first rules of projects that have none (ST-1), then the
    installation's account and, at a first start, its groups, then the permission defaults of
    25 Nov where nobody set them by hand (G), then See others' Runs for groups that give View;
    all once. A failure is tried
    again by the next request. Every database the refusal lets through either moved under
    7957a4150, whose start reconstructed the history of older records and backfilled their
    email proof before the move, or holds no one's work yet: neither runs here any more."""

    __slots__ = (
        "_defaults_update",
        "_done",
        "_history",
        "_installation",
        "_installed",
        "_lock",
        "_others_runs_update",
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
        defaults_update: PermissionDefaultsUpdate,
        others_runs_update: SeeOthersRunsUpdate,
    ) -> None:
        self._storage = storage
        self._history = history
        self._installed = installed
        self._project_settings = project_settings
        self._installation = installation
        self._start = start
        self._defaults_update = defaults_update
        self._others_runs_update = others_runs_update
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
                # Before the groups: a first start interrupted after them is still one (G).
                first_start = not await self._start.moved()
                await self._defaults_update.apply_once(installation.id, first_start=first_start)
                await self._others_runs_update.apply_once(installation.id, first_start=first_start)
                await self._start.make_on_first_start(installation.id)
                await self._start.mark_project_groups_view()
                self._done = True
