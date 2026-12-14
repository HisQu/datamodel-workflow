"""A project's rules (accounts.md ST-1): read them, change them with a reason, record a new
project's first rules from the installation's defaults, answer the fact module B needs
for whose own coverage counts in a merge (ADR-0028-D3, ST-2), and admit library pins (JD-2).

Every change is an immutable `project_settings_changed` record in the permission history
holding the whole set afterwards; the newest record is in force.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permission_sets import Grant, Permission, SystemGroup
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.project_settings import (
    ProjectRuleName,
    ProjectSettings,
    ProjectSettingsChange,
    item_needs_second_reviewer,
    new_members_join,
    own_work_counts,
)
from dmw.accounts.domain.rule_history import RuleRecordChange, named_groups, rules_before_each
from dmw.accounts.domain.values import checked_reason, invalid_value
from dmw.accounts.services.permission_history import rule_record_change
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ProjectRulesChanged

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId, PermissionEventId
    from dmw.accounts.domain.installation_settings import InstallationSettings
    from dmw.accounts.domain.permission_history import PermissionEvent
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.installation_settings import InstalledSettings
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.accounts.services.rules_in_force import RulesInForce
    from dmw.kernel.config import ChangeKind
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ItemId, ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class RuleChange:
    """The newest record that changed one rule, and what it changed, so the Rules tab shows it
    "from → to" as History does (the orchestrator, 18 Nov)."""

    actor: UserId | None
    at: datetime
    reason: str
    """Empty for the project's first record, which copies the installation's defaults."""
    values: RuleRecordChange
    group_removed: bool = False
    """The change is the removal of the group the rule names, from its removal event: since
    then new members join Readers (walk 8 of 19 Nov). No reason: a removal records none."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectRules:
    """A project's rules as its settings page shows them."""

    settings: ProjectSettings
    last_changes: dict[ProjectRuleName, RuleChange]
    installation: InstallationSettings
    """What the installation sets for every project, shown read-only beside the rules."""
    curatable_item_kinds: tuple[ItemKindName, ...]
    """Every kind a curator assignment can name, as modules B and D register them."""


type OwnWorkRule = Callable[[UserId, ChangeKind, ItemKindName, ItemId], bool]
"""Whether an author covers their own work on one item whose change is of a class, without
curating it (ADR-0028 amendment of 14 Dec)."""
type SecondReviewerRule = Callable[[UserId, ChangeKind, ItemKindName, ItemId], bool]
"""Whether an author's own coverage of one item, whose change is of a class, needs a second
reviewer (ADR-0028-D1, D3)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class _ReviewFacts:
    settings: ProjectSettings
    state: PermissionState
    members: frozenset[UserId]
    administrators: frozenset[UserId]
    exempt: UserId | None
    settled: bool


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
        # Both sides as they act, from one reading of whether their groups exist: a draft that
        # sends back a group deleted since changes nothing, and nothing is written for it.
        stored = await self._rules_in_force.stored(project_id)
        settings = settings.with_retired_from(stored)
        gone = await self._rules_in_force.missing(
            (stored.new_member_group, settings.new_member_group)
        )
        current, settings = new_members_join(stored, gone), new_members_join(settings, gone)
        chosen = settings.new_member_group
        if chosen is not None and chosen != current.new_member_group:
            await self._require_own_group(project_id, chosen)
        changed = current.changed_rules(settings)
        if not changed:
            raise invalid_value(
                field="settings", rule="changed", message="The rules already have these values."
            )
        if ProjectRuleName.NEW_MEMBER_GROUP not in changed:
            # Unchanged as it acts: the record keeps what was stored, a group deleted since too.
            settings = replace(settings, new_member_group=stored.new_member_group)
        await self._history.settings_recorded(
            project_id,
            ProjectSettingsChange(settings=settings, changed=changed, reason=reason),
            actor=principal.user_id,
        )
        await self._events.publish(
            ProjectRulesChanged(project_id, frozenset(name.value for name in changed))
        )
        return await self._rules(project_id)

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

    async def second_reviewer_rule(self, project_id: ProjectId) -> SecondReviewerRule:
        """The self-merge fact for module B (ADR-0028-D1, D3; ST-2), per author and item:
        whether their own coverage of an item whose change is of a class needs a second
        reviewer, from that class's row of the merge rules in their column and whether
        someone else curates the item. The installation in its own project "DMW" needs no
        second reviewer: it installs only the core a release ships, which was reviewed where
        DMW is built (ADR-0037 D1; decided by Johannes 2026-10-27). In every other project
        it is no exception. The caller has checked access to the project. If the rule
        changed while it was read, every author needs a second reviewer (fail closed)."""
        facts = await self._review_facts(project_id, item_curations=True)

        def second_reviewer_required(
            author: UserId, kind: ChangeKind, item_kind: ItemKindName, item_id: ItemId
        ) -> bool:
            return author != facts.exempt and (
                not facts.settled
                or item_needs_second_reviewer(
                    facts.settings,
                    kind,
                    administrator=author in facts.administrators,
                    member_count=len(facts.members),
                    other_curator=_others_curating(facts, project_id, author, item_kind, item_id)
                    is not _OthersCurating.NOBODY,
                )
            )

        return second_reviewer_required

    async def own_work_rule(self, project_id: ProjectId) -> OwnWorkRule:
        """Module B's fact for an author's own work (ADR-0028 amendment of 14 Dec): whether
        an author covers their own change to one item without curating it, from the row of the
        change's class in their column (`own_work_counts`) and whether someone else curates
        the item, by its kind or by an item-specific assignment that keeps it for them. The
        caller has checked that the author may propose changes in the project. If the rule
        changed while it was read, nobody's does (fail closed)."""
        facts = await self._review_facts(project_id, item_curations=True)

        def counts(
            author: UserId, kind: ChangeKind, item_kind: ItemKindName, item_id: ItemId
        ) -> bool:
            others = _others_curating(facts, project_id, author, item_kind, item_id)
            return facts.settled and own_work_counts(
                facts.settings,
                kind,
                administrator=author in facts.administrators,
                member_count=len(facts.members),
                other_curator=others is not _OthersCurating.NOBODY,
                protected=others is _OthersCurating.KEEP_IT,
            )

        return counts

    async def _review_facts(
        self, project_id: ProjectId, *, item_curations: bool = False
    ) -> _ReviewFacts:
        """The rules in force and the people they count, from one read of the groups: the
        project's members (View, the installation's account aside), its Administrators
        group's people, and the installation where its own project exempts it. "Alone"
        counts people only. `settled`: the rules were the same after the read."""
        settings = await self.in_force(project_id)
        state = await self._reader.whole(item_curations_in=project_id if item_curations else None)
        installation = await self._storage.users.find_installation()
        members = set(
            await self._reader.holders_in(project_id, Grant(Permission.VIEW), state=state)
        )
        exempt = None
        if installation is not None:
            dmw = await self._storage.projects.find_installation_owned()
            if dmw is not None and dmw.id == project_id:
                exempt = installation.id
            members.discard(installation.id)
        group = state.system_group(SystemGroup.PROJECT_ADMINISTRATORS, project_id)
        return _ReviewFacts(
            settings=settings,
            state=state,
            members=frozenset(members),
            administrators=state.people_in(group) if group is not None else frozenset(),
            exempt=exempt,
            settled=await self.in_force(project_id) == settings,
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
        settings = await self._rules_in_force.from_records(project_id, records, installation)
        return ProjectRules(
            settings=settings,
            last_changes=await self._last_changes(project_id, records, settings),
            installation=installation,
            curatable_item_kinds=self._curatable_kinds,
        )

    async def _last_changes(
        self, project_id: ProjectId, records: list[PermissionEvent], acting: ProjectSettings
    ) -> dict[ProjectRuleName, RuleChange]:
        """Each rule's newest record, with the rules before and after it as they acted then
        (`rule_record_change`), read once per record. Where the rules now (`acting`) say Readers
        for a stored group without a row, the group's removal is the rule's last change."""
        last: dict[ProjectRuleName, PermissionEvent] = {}
        for record in records:
            for name in () if record.settings is None else record.settings.changed:
                last[name] = record
        befores = rules_before_each(records, None)
        named: set[GroupId] = set()
        for record in last.values():
            for rules in (befores[record.id], record.settings and record.settings.settings):
                named |= named_groups(rules) if rules else frozenset()
        stored = records[-1].settings.settings if records and records[-1].settings else None
        gone = None if stored is None or acting.new_member_group else stored.new_member_group
        named |= {gone} if gone else set()
        events = self._storage.permission_events
        removals = await events.removals(project_id, named)
        values: dict[PermissionEventId, RuleRecordChange] = {}
        for record in last.values():
            if record.id not in values and record.settings is not None:
                values[record.id] = await rule_record_change(
                    events,
                    project_id,
                    record.id,
                    before=befores[record.id],
                    after=record.settings.settings,
                    removals=removals,
                )
        changes = {
            name: RuleChange(
                actor=record.actor,
                at=record.at,
                reason=record.settings.reason if record.settings else "",
                values=values[record.id],
            )
            for name, record in last.items()
        }
        removal = None if gone is None else removals.get(gone)
        if stored is not None and gone is not None and removal and removal.group_change:
            changes[ProjectRuleName.NEW_MEMBER_GROUP] = RuleChange(
                actor=removal.actor,
                at=removal.at,
                reason="",
                values=RuleRecordChange(
                    before=stored,
                    after=new_members_join(stored, {gone}),
                    group_names={gone: removal.group_change.group_name},
                ),
                group_removed=True,
            )
        return changes


class _OthersCurating(Enum):
    """Whether someone besides an author curates an item, and how."""

    NOBODY = "nobody"
    BY_KIND = "by_kind"
    """By the item's kind, or by an item-specific assignment in a broader scope."""
    KEEP_IT = "keep_it"
    """By an assignment of this very item, which keeps it for them (F-A)."""


def _others_curating(
    facts: _ReviewFacts,
    project_id: ProjectId,
    author: UserId,
    item_kind: ItemKindName,
    item_id: ItemId,
) -> _OthersCurating:
    """Whether a member besides `author` curates the item; `facts` read item curations."""
    others = facts.members - {author}
    state = facts.state
    scopes = [
        scope
        for (project, person), held in state.item_curations.items()
        if project == project_id and person in others
        for scope in held
        if scope.covers(item_kind, item_id)
    ]
    if any(scope.item_id == item_id for scope in scopes):
        return _OthersCurating.KEEP_IT
    curate = Grant(Permission.CURATE, item_kind)
    by_kind = any(state.project_holdings(person, project_id).holders(curate) for person in others)
    return _OthersCurating.BY_KIND if scopes or by_kind else _OthersCurating.NOBODY
