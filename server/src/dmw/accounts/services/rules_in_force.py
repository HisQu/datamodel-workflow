"""`RulesInForce`: a project's rules now (accounts.md ST-1), the one reader that permission
checks and the settings service share. They read as they act (`new_members_join`): a stored rule
naming a group removed since says Readers to every reader (Sol, 18 Nov)."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.project_settings import new_members_join, project_settings_at

if TYPE_CHECKING:
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.project_settings import ProjectSettings
    from dmw.accounts.persistence.ports.history import PermissionEventRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.kernel.ids import ProjectId


@final
class RulesInForce:
    __slots__ = ("_clock", "_installed", "_permission_events")

    def __init__(
        self,
        permission_events: PermissionEventRecords,
        clock: Clock,
        installed: InstalledSettings,
    ) -> None:
        self._permission_events = permission_events
        self._clock = clock
        self._installed = installed

    async def of(self, project_id: ProjectId) -> ProjectSettings:
        """The project's rules now, read as one record. The caller has checked access to
        the project."""
        settings = await self._permission_events.settings_in_force(project_id, self._clock.now())
        # A project whose first record failed to write has the installation's defaults.
        if settings is None:
            settings = (await self._installed.current()).new_projects
        return await self.acting(project_id, settings)

    async def acting(self, project_id: ProjectId, settings: ProjectSettings) -> ProjectSettings:
        """`settings` as they act now (`new_members_join`): one indexed read of the removal of
        the group they name, and none where they name none."""
        named = settings.new_member_group
        if named is None:
            return settings
        return new_members_join(
            settings, await self._permission_events.removals(project_id, {named})
        )

    async def from_records(
        self,
        project_id: ProjectId,
        records: list[PermissionEvent],
        installation: InstallationSettings,
    ) -> ProjectSettings:
        """The rules now, from the project's records already read for their history."""
        settings = project_settings_at(project_id, records, self._clock.now())
        # A project whose first record failed to write has the installation's defaults.
        return await self.acting(project_id, settings or installation.new_projects)
