"""`InstallationStart`: groups as permission sets at the installation's start (permissions
revision 3, R3-6; accepted by Johannes on 1 Nov 2026).

7957a4150's start moved every installation that had roles to groups, after asking the check
before the move and the new one every question and finding no answer changed; it recorded the
move. Later releases carry neither that mapping nor the old check: 7957a4150 is a required
upgrade stop, as GitLab's are. So each start, before anything is written:

- the move recorded: nothing to do;
- no person's account and no project: a first start, which gets the installation's
  Administrators and Everyone, and the record (`make_on_first_start`, signed by the
  installation's account once it exists);
- anything else is a database from before the move that never moved. The start refuses,
  writing nothing, and names the release to start on it once first (`refuse_unmoved`).

A first start that stopped part way has made at most the installation's own groups, which are
no work of anyone's: the next start finishes it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.installation_groups import (
    FIRST_START_REPORT,
    MIGRATION_NAME,
    baseline_events,
    installation_groups,
)
from dmw.accounts.domain.permission_sets import PROJECT_GROUP_GRANTS_MARK
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.kernel.ids import UserId

UPGRADE_STOP: Final = "7957a4150"
"""The last release that moves a database from before groups as permission sets."""


@final
class InstallationStart:
    __slots__ = ("_clock", "_installed", "_storage")

    def __init__(
        self, *, storage: AccountRecords, installed: InstalledSettings, clock: Clock
    ) -> None:
        self._storage = storage
        self._installed = installed
        self._clock = clock

    async def refuse_unmoved(self) -> None:
        """Raise, writing nothing, if the database holds someone's work from before the move
        and never moved."""
        if await self.moved():
            return
        storage = self._storage
        if await storage.users.list_all() or await storage.projects.list_by_ids(None):
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "This database is from before groups as permission sets and never moved to "
                f"them. Start DMW {UPGRADE_STOP} on it once: its start moves it after proving "
                "that nobody's access changes. Then start this release (docs/deploy.md D-9).",
                details={"upgrade_through": UPGRADE_STOP},
            )

    async def make_on_first_start(self, installation: UserId) -> None:
        """At a first start, after `refuse_unmoved`: the installation's Administrators and
        Everyone, signed by the installation's account, and the record of the move."""
        if await self.moved():
            return
        storage = self._storage
        at = self._clock.now()
        state = installation_groups(
            create_projects=(await self._installed.current()).members_create_projects,
            actor=installation,
            at=at,
        )
        for group in state.groups.values():
            await storage.groups.insert(group)
        for permissions in state.permissions.values():
            await storage.group_permissions.insert(permissions)
        for order in state.orders.values():
            await storage.group_orders.insert(order)
        for event in baseline_events(state, actor=installation, at=at):
            await storage.permission_events.insert_once(event)
        await storage.permission_migrations.mark_applied(MIGRATION_NAME, FIRST_START_REPORT, at=at)

    async def mark_project_groups_view(self) -> None:
        """Once: when this installation first ran with PRV-173, which the permission history
        reads (Q-67). The mark's name is its key, so a later or simultaneous start keeps the
        first time."""
        marks = self._storage.permission_migrations
        if await marks.applied_at(PROJECT_GROUP_GRANTS_MARK) is None:
            await marks.mark_applied(
                PROJECT_GROUP_GRANTS_MARK, FIRST_START_REPORT, at=self._clock.now()
            )

    async def moved(self) -> bool:
        """Whether groups as permission sets were made: false only before a first start."""
        return await self._storage.permission_migrations.applied_at(MIGRATION_NAME) is not None
