"""Recording and reading which project permissions existed when (Q-67).

The services that grant or revoke a membership, a project role or a curator assignment
record an event right after the change. Without transactions this is a second write: if
it fails, the change stands, the request fails, and the failure is logged.

Records made before the history existed were reconstructed once (`reconstructed: true`) by
the releases up to the upgrade stop 7957a4150, before its move to groups as permission sets;
a start refuses a database that never moved (`InstallationStart.refuse_unmoved`).
"""

from __future__ import annotations

import logging
from collections import Counter
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.accounts.domain.group_history import group_permissions_at
from dmw.accounts.domain.identifiers import PermissionEventId
from dmw.accounts.domain.installation_groups import MIGRATION_NAME
from dmw.accounts.domain.permission_history import (
    AccountStateChange,
    CurationGrant,
    GroupChangeRecord,
    GroupCurationRecord,
    GroupRoleRecord,
    MembershipGrant,
    PermissionChange,
    PermissionEvent,
    ProjectPermissions,
    permissions_at,
)
from dmw.accounts.domain.permission_sets import SystemGroup
from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.project_lifecycle import ProjectEvent
from dmw.accounts.domain.rule_history import RuleRecordChange, named_groups, rules_before_each
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from datetime import datetime

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.project_lifecycle import ProjectTransition
    from dmw.accounts.domain.project_settings import ProjectSettings, ProjectSettingsChange
    from dmw.accounts.domain.projects import CuratorAssignment, ProjectRole
    from dmw.accounts.domain.users import AccountState, User
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.kernel.ids import ProjectId, UserId

_logger: Final = logging.getLogger(__name__)

_LIFECYCLE_CHANGES: Final = MappingProxyType(
    {
        ProjectEvent.DELETE: PermissionChange.PROJECT_DELETED,
        ProjectEvent.RESTORE: PermissionChange.PROJECT_RESTORED,
        ProjectEvent.FINISH_PURGE: PermissionChange.PROJECT_PURGED,
    }
)
"""The lifecycle moves the history shows (F121); starting a purge shows only as its end."""

type _LifecycleLine = tuple[PermissionChange, UserId | None, datetime]
"""A lifecycle line as the reconciliation counts it: change, actor and stored time."""


@final
class PermissionHistoryService:
    __slots__ = ("_access", "_clock", "_storage")

    def __init__(self, *, storage: AccountRecords, access: AccessControl, clock: Clock) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock

    # ------------------------------------------------------------------ reading

    async def history(
        self, principal: Principal, project_id: ProjectId, *, limit: int
    ) -> list[PermissionEvent]:
        """The project's newest `limit` events, oldest first. Needs `manage_members`."""
        await self._require_may_read(principal, project_id)
        return await self._storage.permission_events.list_for(project_id, limit=limit)

    async def rule_record_changes(
        self, principal: Principal, project_id: ProjectId, page: Sequence[PermissionEvent]
    ) -> dict[PermissionEventId, RuleRecordChange]:
        """What each rules record of `page`, a run of the project's `history`, changed: the
        rules before it, and the names its groups had then (walk 4 of 17 Nov). Reads bounded by
        the page (`page_rule_changes`). Needs `manage_members`."""
        await self._require_may_read(principal, project_id)
        return await page_rule_changes(self._storage.permission_events, project_id, page)

    async def permissions_at(
        self, principal: Principal, project_id: ProjectId, at: datetime
    ) -> ProjectPermissions:
        """What each person held in the project at `at`, and who curated single items: from
        the group events once the move to groups as permission sets ran, from the role events
        before it."""
        await self._require_may_read(principal, project_id)
        storage = self._storage
        events = await storage.permission_events.list_for(project_id, limit=None)
        moved = await storage.permission_migrations.applied_at(MIGRATION_NAME)
        if moved is None or at < moved:
            return permissions_at(project_id, events, at)
        installation = await storage.permission_events.installation_group_events()
        everyone = next(
            (
                record.group_id
                for record in await storage.group_permissions.list_all()
                if record.system is SystemGroup.EVERYONE
            ),
            None,
        )
        return group_permissions_at(project_id, [*events, *installation], at, everyone=everyone)

    async def _require_may_read(self, principal: Principal, project_id: ProjectId) -> None:
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)

    # ---------------------------------------------------------------- recording

    async def account_changed(
        self, user: User, previous: AccountState | None, *, actor: UserId
    ) -> None:
        await self._storage.permission_events.insert_account_event(
            AccountStateChange(
                id=PermissionEventId.generate(),
                user_id=user.id,
                actor=actor,
                at=self._clock.now(),
                previous_state=previous,
                state=user.state,
            )
        )

    async def account_history(
        self, principal: Principal, *, limit: int = 200
    ) -> list[AccountStateChange]:
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        return await self._storage.permission_events.account_history(limit=limit)

    async def membership_granted(
        self, project_id: ProjectId, user_id: UserId, role: ProjectRole, *, actor: UserId
    ) -> None:
        await self._record(
            project_id,
            PermissionChange.MEMBERSHIP_GRANTED,
            user_id,
            membership=MembershipGrant(role=role),
            actor=actor,
        )

    async def project_role_changed(
        self, project_id: ProjectId, user_id: UserId, role: ProjectRole, *, actor: UserId
    ) -> None:
        await self._record(
            project_id,
            PermissionChange.PROJECT_ROLE_CHANGED,
            user_id,
            membership=MembershipGrant(role=role),
            actor=actor,
        )

    async def membership_revoked(
        self, project_id: ProjectId, user_id: UserId, *, actor: UserId
    ) -> None:
        await self._record(project_id, PermissionChange.MEMBERSHIP_REVOKED, user_id, actor=actor)

    async def curation_granted(self, assignment: CuratorAssignment, *, actor: UserId) -> None:
        await self._record_curation(PermissionChange.CURATION_GRANTED, assignment, actor=actor)

    async def curation_revoked(self, assignment: CuratorAssignment, *, actor: UserId) -> None:
        await self._record_curation(PermissionChange.CURATION_REVOKED, assignment, actor=actor)

    async def group_role_recorded(
        self,
        project_id: ProjectId,
        change: PermissionChange,
        group: GroupRoleRecord,
        *,
        actor: UserId,
    ) -> None:
        """A project gave a group a role, changed it or took it away (F18)."""
        await self._record(project_id, change, None, group=group, actor=actor)

    async def group_curation_recorded(
        self, project_id: ProjectId, curation: GroupCurationRecord, *, actor: UserId
    ) -> None:
        """The kinds a group curates in a project changed (F133); none once taken."""
        await self._record(
            project_id,
            PermissionChange.GROUP_CURATION_CHANGED,
            None,
            group_curation=curation,
            actor=actor,
        )

    async def group_recorded(
        self,
        project_id: ProjectId | None,
        change: PermissionChange,
        record: GroupChangeRecord,
        *,
        actor: UserId,
        user_id: UserId | None = None,
    ) -> None:
        """A change of groups as permission sets: in a project, or (`project_id` None) of an
        installation group itself, which every project including it sees."""
        await self._record(project_id, change, user_id, group_change=record, actor=actor)

    async def order_recorded(
        self, project_id: ProjectId | None, group_ids: tuple[GroupId, ...], *, actor: UserId
    ) -> None:
        await self._record(
            project_id, PermissionChange.GROUP_ORDER_CHANGED, None, order=group_ids, actor=actor
        )

    async def project_lifecycle_recorded(
        self, project_id: ProjectId, transition: ProjectTransition
    ) -> None:
        """A project was deleted, restored or purged (F121); it concerns everyone. The line
        carries the move's own time, so `reconcile_project_lifecycles` knows it is there."""
        change = _LIFECYCLE_CHANGES.get(transition.event)
        if change is not None:
            await self._record(project_id, change, None, actor=transition.actor, at=transition.at)

    async def reconcile_project_lifecycles(self) -> int:
        """At each start: a line for every move a project's record kept whose line failed to
        write, matched by change, actor and time, so a second run writes none. Returns how
        many it wrote."""
        written = 0
        for project in await self._storage.projects.list_with_transitions():
            # Counted, not a set: the same move by the same person at the same stored
            # millisecond twice needs two lines.
            kept: Counter[_LifecycleLine] = Counter(
                (change, transition.actor, transition.at)
                for transition in project.transitions
                if (change := _LIFECYCLE_CHANGES.get(transition.event)) is not None
            )
            recorded: Counter[_LifecycleLine] = Counter(
                (event.change, event.actor, event.at)
                for event in await self._storage.permission_events.lifecycle_records(project.id)
            )
            missing = kept - recorded
            for (change, actor, at), count in missing.items():
                for _ in range(count):
                    await self._record(project.id, change, None, actor=actor, at=at)
                    written += 1
        return written

    async def settings_recorded(
        self, project_id: ProjectId, change: ProjectSettingsChange, *, actor: UserId | None
    ) -> None:
        await self._record(
            project_id,
            PermissionChange.PROJECT_SETTINGS_CHANGED,
            None,
            settings=change,
            actor=actor,
        )

    async def _record_curation(
        self, change: PermissionChange, assignment: CuratorAssignment, *, actor: UserId
    ) -> None:
        await self._record(
            assignment.project_id,
            change,
            assignment.user_id,
            curation=CurationGrant(assignment_id=assignment.id, scope=assignment.scope),
            actor=actor,
        )

    async def _record(  # noqa: PLR0913 - one event, by keyword
        self,
        project_id: ProjectId | None,
        change: PermissionChange,
        user_id: UserId | None,
        *,
        actor: UserId | None,
        membership: MembershipGrant | None = None,
        curation: CurationGrant | None = None,
        settings: ProjectSettingsChange | None = None,
        group: GroupRoleRecord | None = None,
        group_curation: GroupCurationRecord | None = None,
        group_change: GroupChangeRecord | None = None,
        order: tuple[GroupId, ...] | None = None,
        at: datetime | None = None,
    ) -> None:
        event = PermissionEvent(
            id=PermissionEventId.generate(),
            project_id=project_id,
            change=change,
            user_id=user_id,
            membership=membership,
            curation=curation,
            settings=settings,
            actor=actor,
            at=self._clock.now() if at is None else at,
            reconstructed=actor is None,
            group=group,
            group_curation=group_curation,
            group_change=group_change,
            order=order,
        )
        try:
            await self._storage.permission_events.insert(event)
        except Exception:
            _logger.exception(
                "A permission change was made but not recorded in the history",
                extra=log_fields(project_id=str(project_id), change=change.value),
            )
            raise


class RuleHistoryReads(Protocol):
    """The reads of the permission history a page's rule changes need
    (`PermissionEventRecords`), each one indexed event."""

    async def settings_record_before(
        self, project_id: ProjectId, before: PermissionEventId
    ) -> PermissionEvent | None: ...

    async def group_name_at(
        self, project_id: ProjectId, group_id: GroupId, *, through: PermissionEventId
    ) -> str | None: ...


async def page_rule_changes(
    history: RuleHistoryReads, project_id: ProjectId, page: Sequence[PermissionEvent]
) -> dict[PermissionEventId, RuleRecordChange]:
    """What each rules record of `page`, a run of the project's events in recorded order,
    changed, with work bounded by the page, never by the history (Sol, 17 Nov): one read of the
    record before its first rules record, and for each rules record one read per group its rules
    before and after name (today at most two), each a single indexed event. A page with no rules
    record reads nothing more."""
    records = [event for event in page if event.settings is not None]
    if not records:
        return {}
    previous = await history.settings_record_before(project_id, records[0].id)
    befores = rules_before_each(
        records, previous.settings.settings if previous and previous.settings else None
    )
    changes: dict[PermissionEventId, RuleRecordChange] = {}
    for record in records:
        before = befores[record.id]
        after = None if record.settings is None else record.settings.settings
        names = await group_names_then(history, project_id, record.id, (before, after))
        changes[record.id] = RuleRecordChange(before=before, group_names=names)
    return changes


async def group_names_then(
    history: RuleHistoryReads,
    project_id: ProjectId,
    record: PermissionEventId,
    rules: Iterable[ProjectSettings | None],
) -> dict[GroupId, str]:
    """The groups `rules` name, by the last names the project's events recorded for them by
    `record`: one indexed read per group; a group no event named is left out."""
    named: set[GroupId] = set()
    for each in rules:
        if each is not None:
            named |= named_groups(each)
    names: dict[GroupId, str] = {}
    for group_id in sorted(named, key=str):
        name = await history.group_name_at(project_id, group_id, through=record)
        if name is not None:
            names[group_id] = name
    return names
