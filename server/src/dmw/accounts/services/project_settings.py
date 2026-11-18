"""A project's rules (accounts.md ST-1): read them, change them with a reason, record a new
project's first rules from the installation's defaults, answer the fact module B needs
for four eyes on executable items (ST-2), and admit library pins (JD-2).

Every change is an immutable `project_settings_changed` record in the permission history
holding the whole set afterwards; the newest record is in force.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permission_sets import Grant, Permission
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.project_settings import (
    SYSTEM_RULE_REASONS,
    ProjectRuleName,
    ProjectSettings,
    ProjectSettingsChange,
    SystemRuleReason,
    executable_items_need_second_reviewer,
)
from dmw.accounts.domain.values import checked_reason, invalid_value
from dmw.accounts.services.permission_history import group_names_then
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ProjectRulesChanged

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId, PermissionEventId
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.accounts.services.rules_in_force import RulesInForce
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class RuleChange:
    """The newest record that changed one rule, and the rules before and after it, so the Rules
    tab shows its change "from → to" as History does (the orchestrator, 18 Nov)."""

    actor: UserId | None
    at: datetime
    reason: str
    """Empty for the project's first record, which copies the installation's defaults."""
    before: ProjectSettings | None
    """None for the project's first record."""
    after: ProjectSettings
    group_names: Mapping[GroupId, str]
    """The groups the rules before and after name, by their names at the record's time."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectRules:
    """A project's rules as its settings page shows them."""

    settings: ProjectSettings
    last_changes: dict[ProjectRuleName, RuleChange]
    installation: InstallationSettings
    """What the installation sets for every project, shown read-only beside the rules."""
    curatable_item_kinds: tuple[ItemKindName, ...]
    """Every kind a curator assignment can name, as modules B and D register them."""


@final
class ProjectSettingsService:
    __slots__ = (
        "_access",
        "_curatable_kinds",
        "_events",
        "_history",
        "_installed",
        "_reader",
        "_rules_in_force",
        "_storage",
    )

    def __init__(  # noqa: PLR0913 - collaborators by keyword
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        history: PermissionHistoryService,
        installed: InstalledSettings,
        rules: RulesInForce,
        reader: PermissionReader,
        curatable_kinds: frozenset[ItemKindName],
        events: EventBus,
    ) -> None:
        self._reader = reader
        self._rules_in_force = rules
        self._events = events
        self._curatable_kinds = tuple(sorted(curatable_kinds, key=lambda kind: kind.name))
        self._storage = storage
        self._access = access
        self._history = history
        self._installed = installed

    async def rules(self, principal: Principal, project_id: ProjectId) -> ProjectRules:
        """The rules in force and who changed each last. Needs `read_project`."""
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        return await self._rules(project_id)

    async def change(
        self, principal: Principal, project_id: ProjectId, settings: ProjectSettings, *, reason: str
    ) -> ProjectRules:
        """Replace the rules, with a reason. Needs `manage_project_settings`. Refuses a
        change that changes nothing, so every record changes something."""
        await self._access.require(
            principal, Action.MANAGE_PROJECT_SETTINGS, ProjectResource(project_id)
        )
        await existing_project(self._storage.projects, project_id)
        reason = checked_reason(reason)
        current = await self.in_force(project_id)
        settings = settings.with_retired_from(current)
        # Checked only when chosen: a chosen group deleted since reads as the Readers, and must
        # not block a change of the other rules, which sends it back unchanged.
        chosen = settings.new_member_group
        if chosen is not None and chosen != current.new_member_group:
            await self._require_own_group(project_id, chosen)
        changed = current.changed_rules(settings)
        if not changed:
            raise invalid_value(
                field="settings", rule="changed", message="The rules already have these values."
            )
        await self._record(
            project_id,
            ProjectSettingsChange(settings=settings, changed=changed, reason=reason),
            actor=principal.user_id,
        )
        return await self._rules(project_id)

    async def group_deleted(
        self, project_id: ProjectId, group_id: GroupId, *, actor: UserId
    ) -> None:
        """Part of deleting one of the project's groups (`PermissionGroupService.delete`): where
        it was the group new members join, they join the Readers again, recorded as a change by
        whoever deleted it, with DMW's reason (walk 6, 17 Nov). The caller has checked access."""
        current = await self.in_force(project_id)
        if current.new_member_group != group_id:
            return
        await self._record(
            project_id,
            ProjectSettingsChange(
                settings=replace(current, new_member_group=None),
                changed=frozenset({ProjectRuleName.NEW_MEMBER_GROUP}),
                reason=SYSTEM_RULE_REASONS[SystemRuleReason.NEW_MEMBER_GROUP_DELETED],
            ),
            actor=actor,
        )

    async def _record(
        self, project_id: ProjectId, change: ProjectSettingsChange, *, actor: UserId
    ) -> None:
        await self._history.settings_recorded(project_id, change, actor=actor)
        await self._events.publish(
            ProjectRulesChanged(project_id, frozenset(name.value for name in change.changed))
        )

    async def record_new_project(self, project_id: ProjectId, *, actor: UserId | None) -> None:
        """A new project's first rules: the installation's defaults now. `actor` None marks
        a project older than rules, recorded once at start-up."""
        await self._history.settings_recorded(
            project_id,
            ProjectSettingsChange(
                settings=(await self._installed.current()).new_projects,
                changed=frozenset(ProjectRuleName),
                reason="",
            ),
            actor=actor,
        )

    async def record_older_projects(self) -> None:
        """Once: projects created before rules existed get the installation's defaults."""
        for project in await self._storage.projects.list_by_ids(None):
            if not await self._storage.permission_events.settings_records(project.id):
                await self.record_new_project(project.id, actor=None)

    async def executable_items_need_second_reviewer(
        self, project_id: ProjectId, deciding: UserId | None = None
    ) -> bool:
        """The four-eyes fact for module B (ST-2), from the merge rules' `executable` row,
        counting people only. The installation, `deciding` in its own project "DMW", needs
        no second reviewer: it installs only the core a release ships, which was reviewed
        where DMW is built (ADR-0037 D1; decided by Johannes 2026-10-27). In every other
        project it is no exception. The caller has checked access to the project."""
        installation = await self._storage.users.find_installation()
        members = set(await self._reader.holders_in(project_id, Grant(Permission.VIEW)))
        if installation is not None:
            if deciding == installation.id:
                dmw = await self._storage.projects.find_installation_owned()
                if dmw is not None and dmw.id == project_id:
                    return False
            members.discard(installation.id)
        return executable_items_need_second_reviewer(
            await self.in_force(project_id), member_count=len(members)
        )

    async def require_pinnable(
        self, principal: Principal, project_id: ProjectId, libraries: Iterable[ProjectId]
    ) -> None:
        """Return if the principal may pin each library into the project (JD-2): they can
        read the library, and its rule `pinning_projects` admits the project. Otherwise
        `PERMISSION_DENIED`. Every project may pin the DMW library, which every project
        holds (ADR-0037 D2). The caller has checked that they may change the project."""
        dmw = await self._storage.projects.find_installation_owned()
        for library in sorted(libraries, key=str):
            if dmw is not None and library == dmw.id:
                continue
            await self._access.require(principal, Action.READ_PROJECT, ProjectResource(library))
            if not (await self.in_force(library)).admits_pins_from(project_id):
                raise DmwError(
                    ErrorCode.PERMISSION_DENIED,
                    "This library may be pinned only into the projects its administrators "
                    "list. Ask them to add this project.",
                    details={
                        "rule": ProjectRuleName.PINNING_PROJECTS.value,
                        "library": str(library),
                        "project": str(project_id),
                    },
                )

    async def in_force_everywhere(self) -> dict[ProjectId, ProjectSettings]:
        """Every project's rules now, for an installation-wide reader such as ResearchSpace's
        composition (knowledge-data.md K-13)."""
        return {
            project.id: await self._rules_in_force.of(project.id)
            for project in await self._storage.projects.list_by_ids(None)
        }

    async def in_force(self, project_id: ProjectId) -> ProjectSettings:
        """The project's rules now, also for other modules through their ports. The caller
        has checked access to the project."""
        return await self._rules_in_force.of(project_id)

    async def _require_own_group(self, project_id: ProjectId, group_id: GroupId) -> None:
        """New members join one of the project's own groups, never another project's or an
        installation group."""
        group = (await self._reader.whole()).groups.get(group_id)
        if group is None or group.project_id != project_id:
            raise invalid_value(
                field="new_member_group",
                rule="project_group",
                message="New members join one of this project's own groups.",
            )

    async def _rules(self, project_id: ProjectId) -> ProjectRules:
        records = await self._storage.permission_events.settings_records(project_id)
        installation = await self._installed.current()
        return ProjectRules(
            settings=self._rules_in_force.from_records(project_id, records, installation),
            last_changes=await self._last_changes(project_id, records),
            installation=installation,
            curatable_item_kinds=self._curatable_kinds,
        )

    async def _last_changes(
        self, project_id: ProjectId, records: list[PermissionEvent]
    ) -> dict[ProjectRuleName, RuleChange]:
        """Each rule's newest record, with the rules before it; group names read once per record."""
        last: dict[ProjectRuleName, tuple[PermissionEvent, ProjectSettingsChange]] = {}
        befores: dict[PermissionEventId, ProjectSettings | None] = {}
        before: ProjectSettings | None = None
        for record in records:
            if record.settings is None:
                continue
            befores[record.id] = before
            before = record.settings.settings
            for name in record.settings.changed:
                last[name] = (record, record.settings)
        names: dict[PermissionEventId, dict[GroupId, str]] = {}
        for record, change in last.values():
            if record.id not in names:
                rules = (befores[record.id], change.settings)
                names[record.id] = await group_names_then(
                    self._storage.permission_events, project_id, record.id, rules
                )
        return {
            name: RuleChange(
                actor=record.actor,
                at=record.at,
                reason=change.reason,
                before=befores[record.id],
                after=change.settings,
                group_names=names[record.id],
            )
            for name, (record, change) in last.items()
        }
