"""`RulesInForce`: a project's rules now (accounts.md ST-1), the one reader that permission
checks and the settings service share."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.project_settings import project_settings_at

if TYPE_CHECKING:
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.project_settings import ProjectSettings
    from dmw.accounts.persistence.permission_events import PermissionEventRepository
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.kernel.ids import ProjectId


@final
class RulesInForce:
    __slots__ = ("_clock", "_installed", "_permission_events")

    def __init__(
        self,
        permission_events: PermissionEventRepository,
        clock: Clock,
        installed: InstalledSettings,
    ) -> None:
        self._permission_events = permission_events
        self._clock = clock
        self._installed = installed

    async def of(self, project_id: ProjectId) -> ProjectSettings:
        """The project's rules now. The caller has checked access to the project."""
        return self.from_records(
            project_id,
            await self._permission_events.settings_records(project_id),
            await self._installed.current(),
        )

    def from_records(
        self,
        project_id: ProjectId,
        records: list[PermissionEvent],
        installation: InstallationSettings,
    ) -> ProjectSettings:
        """The rules now, from the project's records already read."""
        settings = project_settings_at(project_id, records, self._clock.now())
        # A project whose first record failed to write has the installation's defaults.
        return settings if settings is not None else installation.new_projects
