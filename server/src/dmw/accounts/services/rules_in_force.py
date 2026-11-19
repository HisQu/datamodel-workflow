"""`RulesInForce`: a project's rules now (accounts.md ST-1), the one reader that permission
checks and the settings service share. They read as they act (`new_members_join`), with the
group's row as the one truth that it exists: a stored rule naming a group deleted since says
Readers to every reader (Sol and the orchestrator, 19 Nov)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.project_settings import new_members_join, project_settings_at

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.project_settings import ProjectSettings
    from dmw.accounts.persistence.ports.history import PermissionEventRecords
    from dmw.accounts.persistence.ports.projects import GroupRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.kernel.ids import ProjectId


@final
class RulesInForce:
    __slots__ = ("_clock", "_groups", "_installed", "_permission_events")

    def __init__(
        self,
        permission_events: PermissionEventRecords,
        groups: GroupRecords,
        clock: Clock,
        installed: InstalledSettings,
    ) -> None:
        self._permission_events = permission_events
        self._groups = groups
        self._clock = clock
        self._installed = installed

    async def of(self, project_id: ProjectId) -> ProjectSettings:
        """The project's rules now, as they act. The caller has checked access to the project."""
        return await self._acting(await self.stored(project_id))

    async def stored(self, project_id: ProjectId) -> ProjectSettings:
        """The project's rules now as recorded, read as one record."""
        settings = await self._permission_events.settings_in_force(project_id, self._clock.now())
        # A project whose first record failed to write has the installation's defaults.
        return settings if settings is not None else (await self._installed.current()).new_projects

    async def missing(self, group_ids: Iterable[GroupId | None]) -> frozenset[GroupId]:
        """Which of `group_ids` have no row: one read by ID, none where none is named."""
        named = {group_id for group_id in group_ids if group_id is not None}
        if not named:
            return frozenset()
        return frozenset(named - {group.id for group in await self._groups.list_by_ids(named)})

    async def from_records(
        self,
        project_id: ProjectId,
        records: list[PermissionEvent],
        installation: InstallationSettings,
    ) -> ProjectSettings:
        """The rules now, as they act, from the project's records already read for their history."""
        settings = project_settings_at(project_id, records, self._clock.now())
        # A project whose first record failed to write has the installation's defaults.
        return await self._acting(settings or installation.new_projects)

    async def _acting(self, settings: ProjectSettings) -> ProjectSettings:
        return new_members_join(settings, await self.missing((settings.new_member_group,)))
