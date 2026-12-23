"""The installation's settings (accounts.md ST-1): read them, change them with a reason,
and seed the first record from the configuration file at the first start.

Every change is an immutable `installation_settings_changed` record in the permission
history holding the whole set afterwards; the newest record is in force.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import check_installation_groups
from dmw.accounts.domain.installation_settings import (
    DELETED_PROJECT_RESTORE_DAYS_RANGE,
    InstallationSettingName,
    InstallationSettingsRecord,
)
from dmw.accounts.domain.permissions import Action, InstallationResource
from dmw.accounts.domain.values import checked_reason, invalid_value

if TYPE_CHECKING:
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports.history import PermissionEventRecords
    from dmw.accounts.persistence.ports.projects import GroupRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.account_capacity import AccountCapacity, InstallationCapacity
    from dmw.kernel.ids import UserId


@final
class InstalledSettings:
    """The installation's settings in force. Needs no permission: A's own services ask it."""

    __slots__ = ("_clock", "_events", "_first_start")

    def __init__(
        self,
        events: PermissionEventRecords,
        clock: Clock,
        first_start: InstallationSettings,
    ) -> None:
        self._events = events
        self._clock = clock
        self._first_start = first_start

    async def current(self) -> InstallationSettings:
        recorded = await self._recorded()
        return self._first_start if recorded is None else self.completed(recorded)

    def completed(self, settings: InstallationSettings) -> InstallationSettings:
        """`settings` with the reasoning levels, where its record holds none, read as the
        configuration file's."""
        if settings.reasoning_levels is not None:
            return settings
        return replace(settings, reasoning_levels=self._first_start.reasoning_levels)

    async def record_first_start(self) -> None:
        """Once: the configuration file's settings become the first record, its reasoning
        levels read from the file until an administrator changes them."""
        if await self._recorded() is not None:
            return
        await self.record(
            replace(self._first_start, reasoning_levels=None),
            changed=frozenset(InstallationSettingName),
            reason="",
            actor=None,
        )

    async def record(
        self,
        settings: InstallationSettings,
        *,
        changed: frozenset[InstallationSettingName],
        reason: str,
        actor: UserId | None,
    ) -> None:
        if InstallationSettingName.REASONING_LEVELS not in changed:
            # Recorded only once changed: until then a record holds no levels, so a server
            # from before the setting still reads it (a rollback).
            recorded = await self._recorded()
            levels = None if recorded is None else recorded.reasoning_levels
            settings = replace(settings, reasoning_levels=levels)
        await self._events.insert_installation_settings(
            InstallationSettingsRecord(
                settings=settings, changed=changed, reason=reason, actor=actor, at=self._clock.now()
            )
        )

    async def _recorded(self) -> InstallationSettings | None:
        records = await self._events.installation_settings_records(limit=1)
        return records[-1].settings if records else None


@final
class InstallationSettingsService:
    """Reading and changing the installation's settings: administrators only."""

    __slots__ = ("_access", "_capacity", "_events", "_groups", "_installed")

    def __init__(
        self,
        *,
        installed: InstalledSettings,
        events: PermissionEventRecords,
        access: AccessControl,
        groups: GroupRecords,
        capacity: AccountCapacity,
    ) -> None:
        self._capacity = capacity
        self._installed = installed
        self._events = events
        self._access = access
        self._groups = groups

    async def history(
        self, principal: Principal, *, limit: int
    ) -> list[InstallationSettingsRecord]:
        """The newest `limit` records, oldest first; the last is in force."""
        await self._access.require(principal, Action.MANAGE_INSTALLATION, InstallationResource())
        records = await self._events.installation_settings_records(limit=limit)
        return [
            replace(record, settings=self._installed.completed(record.settings))
            for record in records
        ]

    async def capacity(self, principal: Principal) -> InstallationCapacity:
        """The accounts held against the limit and the data volume's free space, now."""
        await self._access.require(principal, Action.MANAGE_INSTALLATION, InstallationResource())
        return await self._capacity.read()

    async def change(
        self, principal: Principal, settings: InstallationSettings, *, reason: str
    ) -> None:
        """Replace the settings, with a reason. Refuses a change that changes nothing."""
        await self._access.require(principal, Action.MANAGE_INSTALLATION, InstallationResource())
        reason = checked_reason(reason)
        current = await self._installed.current()
        # Groups decide these now (permissions revision 3): Everyone's "Create projects", and
        # a group's own "Run agents on the server's API keys". The dead values are still
        # written as they were (slice 4 of 2 Nov; stopping that is a store-format decision).
        settings = replace(
            settings,
            members_create_projects=current.members_create_projects,
            server_key_groups=current.server_key_groups,
            new_projects=settings.new_projects.with_retired_from(current.new_projects),
        )
        changed = current.changed_settings(settings)
        if not changed:
            raise invalid_value(
                field="settings", rule="changed", message="The settings already have these values."
            )
        if settings.new_projects.new_member_group is not None:
            # A new project's groups are made after its first rules: it starts with its Readers.
            raise invalid_value(
                field="new_projects.new_member_group",
                rule="none",
                message="A new project's new members join its Readers until it chooses a group.",
            )
        if settings.deleted_project_restore_days not in DELETED_PROJECT_RESTORE_DAYS_RANGE:
            raise invalid_value(
                field="deleted_project_restore_days",
                rule="range",
                message=f"A deleted project stays restorable for "
                f"{DELETED_PROJECT_RESTORE_DAYS_RANGE.start} to "
                f"{DELETED_PROJECT_RESTORE_DAYS_RANGE.stop - 1} days.",
            )
        if settings.account_limit is not None and settings.account_limit < 1:
            raise invalid_value(
                field="account_limit", rule="range", message="The account limit is at least 1."
            )
        named = list(settings.new_account_groups)
        if named:
            found = {group.id: group for group in await self._groups.list_by_ids(named)}
            check_installation_groups(named, found, field="new_account_groups")
        await self._installed.record(
            settings, changed=changed, reason=reason, actor=principal.user_id
        )
