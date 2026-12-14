"""`PermissionDefaultsUpdate`: once per move, at a start, new permission defaults reach the
installation's defaults for new projects and every existing project, except where someone set
them by hand (`domain/permission_defaults_update.py`, `DEFAULTS_MOVES`). Each move is an
ordinary rules record by the installation's account with Johannes's words as its reason, so
the permission history shows it and a project administrator can change it back.

A first start only marks each move: the configuration file's values are then what the operator
chose. A start that stopped part way runs the unmarked move again: a moved project's newest
record holds the new value, so it no longer moves. Each move logs, per row, how many projects
it moved and how many keep a value someone set by hand.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.installation_groups import MigrationReport
from dmw.accounts.domain.installation_settings import InstallationSettingName
from dmw.accounts.domain.permission_defaults_update import DEFAULTS_MOVES, updated_settings
from dmw.accounts.domain.project_settings import ProjectRuleName, ProjectSettingsChange
from dmw.kernel.events import ProjectRulesChanged

if TYPE_CHECKING:
    from dmw.accounts.domain.permission_defaults_update import DefaultsMove
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.config import ChangeKind
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import UserId


_NOTHING_MOVED: Final = MigrationReport(projects=0, release_snapshots=(), renamed_groups=())
"""`projects`: how many projects it moved."""

_logger: Final = logging.getLogger(__name__)


@final
class PermissionDefaultsUpdate:
    __slots__ = ("_clock", "_events", "_history", "_installed", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        installed: InstalledSettings,
        history: PermissionHistoryService,
        events: EventBus,
        clock: Clock,
    ) -> None:
        self._storage = storage
        self._installed = installed
        self._history = history
        self._events = events
        self._clock = clock

    async def apply_once(self, installation: UserId, *, first_start: bool) -> None:
        """Each move not yet marked: move what nobody set by hand, signed by `installation`,
        and mark it done."""
        for move in DEFAULTS_MOVES:
            await self._apply(move, installation, first_start=first_start)

    async def _apply(self, move: DefaultsMove, installation: UserId, *, first_start: bool) -> None:
        migrations = self._storage.permission_migrations
        if await migrations.applied_at(move.name) is not None:
            return
        if first_start:
            await migrations.mark_applied(move.name, _NOTHING_MOVED, at=self._clock.now())
            return
        records = self._storage.permission_events
        defaults = updated_settings(
            [
                record.settings.new_projects
                for record in await records.installation_settings_records(limit=None)
            ],
            move,
        ).settings
        if defaults is not None:
            current = await self._installed.current()
            await self._installed.record(
                replace(current, new_projects=defaults),
                changed=frozenset({InstallationSettingName.NEW_PROJECTS}),
                reason=move.reason,
                actor=installation,
            )
        moved = 0
        moved_rows: Counter[ChangeKind] = Counter()
        kept_rows: Counter[ChangeKind] = Counter()
        for project in await self._storage.projects.list_by_ids(None):
            history = await records.settings_records(project.id)
            update = updated_settings(
                [event.settings.settings for event in history if event.settings is not None],
                move,
            )
            moved_rows.update(update.moved)
            kept_rows.update(update.kept)
            if update.settings is None:
                continue
            await self._history.settings_recorded(
                project.id,
                ProjectSettingsChange(
                    settings=update.settings,
                    changed=frozenset({ProjectRuleName.MERGE_RULES}),
                    reason=move.reason,
                ),
                actor=installation,
            )
            await self._events.publish(
                ProjectRulesChanged(project.id, frozenset({ProjectRuleName.MERGE_RULES.value}))
            )
            moved += 1
        await migrations.mark_applied(
            move.name, replace(_NOTHING_MOVED, projects=moved), at=self._clock.now()
        )
        for row in move.rows:
            _logger.info(
                "%s: row %s moved in %d projects, kept by hand in %d",
                move.name,
                row.value,
                moved_rows[row],
                kept_rows[row],
            )
