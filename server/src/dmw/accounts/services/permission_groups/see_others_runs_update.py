"""`SeeOthersRunsUpdate`: once, at a start, See others' Runs reaches every existing group that
gives View or is a Curators starter group, and every inclusion that switches View on
(`domain/see_others_runs_update.py`). Each move is an ordinary grants or overrides record by
the installation's account with its reason, so the permission history shows it and a project
can switch it off again.

A first start only marks it: its groups are made with the permission already. A start that
stopped part way runs it again: a moved group holds the permission, so it no longer moves.
Adding a permission takes nobody's access away, so no access change is announced.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.installation_groups import FIRST_START_REPORT
from dmw.accounts.domain.permission_history import PermissionChange
from dmw.accounts.domain.see_others_runs_update import (
    MIGRATION_NAME,
    REASON,
    grants_seeing_others_runs,
    overrides_seeing_others_runs,
)
from dmw.accounts.services.permission_groups.guard import group_record

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.ids import UserId


@final
class SeeOthersRunsUpdate:
    __slots__ = ("_clock", "_history", "_storage")

    def __init__(
        self, *, storage: AccountRecords, history: PermissionHistoryService, clock: Clock
    ) -> None:
        self._storage = storage
        self._history = history
        self._clock = clock

    async def apply_once(self, installation: UserId, *, first_start: bool) -> None:
        """Move every group and inclusion the domain names, signed by `installation`, and mark
        it done."""
        migrations = self._storage.permission_migrations
        if await migrations.applied_at(MIGRATION_NAME) is not None:
            return
        moved = (
            0
            if first_start
            else await self._move_groups(installation) + await self._move_inclusions(installation)
        )
        # `projects` counts what moved here: groups and inclusions.
        report = replace(FIRST_START_REPORT, projects=moved)
        await migrations.mark_applied(MIGRATION_NAME, report, at=self._clock.now())

    async def _move_groups(self, installation: UserId) -> int:
        storage = self._storage
        moved = 0
        for permissions in await storage.group_permissions.list_all():
            grants = grants_seeing_others_runs(permissions.grants, permissions.system)
            group = await storage.groups.find(permissions.group_id)
            if grants is None or group is None:
                continue
            await storage.group_permissions.set_grants(
                group.id, grants, changed_by=installation, changed_at=self._clock.now()
            )
            await self._history.group_recorded(
                group.project_id,
                PermissionChange.GROUP_GRANTS_CHANGED,
                group_record(group, grants=grants, reason=REASON),
                actor=installation,
            )
            moved += 1
        return moved

    async def _move_inclusions(self, installation: UserId) -> int:
        storage = self._storage
        moved = 0
        for inclusion in await storage.group_inclusions.list_all():
            overrides = overrides_seeing_others_runs(inclusion.overrides)
            group = await storage.groups.find(inclusion.group_id)
            if overrides is None or group is None:
                continue
            await storage.group_inclusions.set_overrides(inclusion.project_id, group.id, overrides)
            await self._history.group_recorded(
                inclusion.project_id,
                PermissionChange.GROUP_OVERRIDES_CHANGED,
                group_record(group, overrides=overrides, reason=REASON),
                actor=installation,
            )
            moved += 1
        return moved
