"""A project's rules (accounts.md PS-1, PS-2): read them, change one with a reason, and
answer the fact module B needs for four eyes on executable items.

Every change is a `project_setting_changed` event in the permission history; the value in
force is the fold of those events over the installation's defaults. Built provisionally,
awaiting acceptance: the first rule decides who may merge (ADR-0028 is proposed).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permission_history import PermissionChange
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.project_settings import (
    ProjectSettingChange,
    ProjectSettingName,
    ProjectSettings,
    ProjectSettingValue,
    checked_reason,
    executable_items_need_second_reviewer,
    parse_setting_value,
    project_settings_at,
)
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.storage import AccountsStorage
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class SettingLastChange:
    actor: UserId | None
    at: datetime
    reason: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectSettingState:
    """One rule as the settings page shows it."""

    name: ProjectSettingName
    value: ProjectSettingValue
    installation_default: ProjectSettingValue
    last_change: SettingLastChange | None
    """None while the rule has never been changed in this project."""


@final
class ProjectSettingsService:
    __slots__ = ("_access", "_clock", "_defaults", "_history", "_storage")

    def __init__(
        self,
        *,
        storage: AccountsStorage,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        defaults: ProjectSettings,
    ) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history
        self._defaults = defaults

    @property
    def defaults(self) -> ProjectSettings:
        """The installation's defaults every project starts with."""
        return self._defaults

    async def list_settings(
        self, principal: Principal, project_id: ProjectId
    ) -> list[ProjectSettingState]:
        """Every rule with its value, default and last change. Needs `read_project`."""
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        return self._states(await self._setting_events(project_id))

    async def change(
        self,
        principal: Principal,
        project_id: ProjectId,
        name: ProjectSettingName,
        *,
        value: str,
        reason: str,
    ) -> list[ProjectSettingState]:
        """Set one rule, with a reason. Needs `manage_project_settings`. Refuses a value
        already in force, so every recorded change changes something."""
        await self._access.require(
            principal, Action.MANAGE_PROJECT_SETTINGS, ProjectResource(project_id)
        )
        await existing_project(self._storage.projects, project_id)
        typed_value = parse_setting_value(name, value)
        change = ProjectSettingChange(name=name, value=typed_value, reason=checked_reason(reason))
        events = await self._setting_events(project_id)
        if self._current(events).value_of(name) == typed_value:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The rule already has this value.",
                details={"field": "value", "setting": name.value},
            )
        await self._history.setting_changed(project_id, change, actor=principal.user_id)
        return self._states(await self._setting_events(project_id))

    async def executable_items_need_second_reviewer(self, project_id: ProjectId) -> bool:
        """The four-eyes fact for module B (PS-2): the project's rule now and whether it has
        more than one member. The caller has checked access to the project."""
        settings = self._current(await self._setting_events(project_id))
        member_count = len(await self._storage.memberships.list_for_project(project_id))
        return executable_items_need_second_reviewer(
            settings.executable_items_require_second_reviewer, member_count=member_count
        )

    async def _setting_events(self, project_id: ProjectId) -> list[PermissionEvent]:
        events = await self._storage.permission_events.list_for(project_id, limit=None)
        return [
            event for event in events if event.change is PermissionChange.PROJECT_SETTING_CHANGED
        ]

    def _current(self, events: list[PermissionEvent]) -> ProjectSettings:
        if not events:
            return self._defaults
        return project_settings_at(events[0].project_id, self._defaults, events, self._clock.now())

    def _states(self, events: list[PermissionEvent]) -> list[ProjectSettingState]:
        current = self._current(events)
        last_changes: dict[ProjectSettingName, SettingLastChange] = {}
        for event in events:
            if event.setting is not None:
                last_changes[event.setting.name] = SettingLastChange(
                    actor=event.actor, at=event.at, reason=event.setting.reason
                )
        return [
            ProjectSettingState(
                name=name,
                value=current.value_of(name),
                installation_default=self._defaults.value_of(name),
                last_change=last_changes.get(name),
            )
            for name in ProjectSettingName
        ]
