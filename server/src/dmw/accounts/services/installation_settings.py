"""The installation's settings (accounts.md ST-1): read them, change them with a reason,
and seed the first record from the configuration file at the first start.

Every change is an immutable `installation_settings_changed` record in the permission
history holding the whole set afterwards; the newest record is in force.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.identifiers import PermissionEventId
from dmw.accounts.domain.installation_settings import (
    InstallationSettingName,
    InstallationSettingsRecord,
)
from dmw.accounts.domain.permissions import Action, InstallationResource
from dmw.accounts.domain.values import checked_reason, invalid_value
from dmw.accounts.persistence.settings_documents import (
    InstallationSettingsDocument,
    InstallationSettingsEvent,
)
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.permission_events import PermissionEventRepository
    from dmw.accounts.persistence.projects import ProjectRepository
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl


@final
class InstalledSettings:
    """The installation's settings in force. Needs no permission: A's own services ask it."""

    __slots__ = ("_clock", "_events", "_first_start")

    def __init__(
        self,
        events: PermissionEventRepository,
        clock: Clock,
        first_start: InstallationSettings,
    ) -> None:
        self._events = events
        self._clock = clock
        self._first_start = first_start

    async def current(self) -> InstallationSettings:
        records = await self._events.installation_settings_records(limit=1)
        return records[-1].settings.domain() if records else self._first_start

    async def record_first_start(self) -> None:
        """Once: the configuration file's settings become the first record."""
        if await self._events.installation_settings_records(limit=1):
            return
        await self.record(
            self._first_start, changed=frozenset(InstallationSettingName), reason="", actor=None
        )

    async def record(
        self,
        settings: InstallationSettings,
        *,
        changed: frozenset[InstallationSettingName],
        reason: str,
        actor: UserId | None,
    ) -> None:
        await self._events.insert_installation_settings(
            InstallationSettingsEvent(
                id=PermissionEventId.generate().value,
                actor=actor.value if actor is not None else None,
                at=self._clock.now(),
                settings=InstallationSettingsDocument.of(settings),
                changed=sorted(changed),
                reason=reason,
            )
        )


@final
class InstallationSettingsService:
    """Reading and changing the installation's settings: administrators only."""

    __slots__ = ("_access", "_events", "_installed", "_projects")

    def __init__(
        self,
        *,
        installed: InstalledSettings,
        events: PermissionEventRepository,
        access: AccessControl,
        projects: ProjectRepository,
    ) -> None:
        self._installed = installed
        self._events = events
        self._access = access
        self._projects = projects

    async def history(
        self, principal: Principal, *, limit: int
    ) -> list[InstallationSettingsRecord]:
        """The newest `limit` records, oldest first; the last is in force."""
        await self._access.require(principal, Action.MANAGE_INSTALLATION, InstallationResource())
        return [
            InstallationSettingsRecord(
                settings=record.settings.domain(),
                changed=frozenset(record.changed),
                reason=record.reason,
                actor=UserId(record.actor) if record.actor is not None else None,
                at=record.at,
            )
            for record in await self._events.installation_settings_records(limit=limit)
        ]

    async def change(
        self, principal: Principal, settings: InstallationSettings, *, reason: str
    ) -> None:
        """Replace the settings, with a reason. Refuses a change that changes nothing. Whoever
        changes the libraries for new projects admits their pins (JD-2): each must exist."""
        await self._access.require(principal, Action.MANAGE_INSTALLATION, InstallationResource())
        reason = checked_reason(reason)
        current = await self._installed.current()
        changed = current.changed_settings(settings)
        if not changed:
            raise invalid_value(
                field="settings", rule="changed", message="The settings already have these values."
            )
        if InstallationSettingName.NEW_PROJECT_LIBRARIES in changed:
            for library in sorted(settings.new_project_libraries, key=str):
                await existing_project(self._projects, library)
            admitted_by = principal.user_id if settings.new_project_libraries else None
        else:
            admitted_by = current.new_project_libraries_admitted_by
        await self._installed.record(
            replace(settings, new_project_libraries_admitted_by=admitted_by),
            changed=changed,
            reason=reason,
            actor=principal.user_id,
        )

    async def in_force(self) -> InstallationSettings:
        """The settings now, for server work such as starting a new project. The caller
        decides who sees them."""
        return await self._installed.current()
