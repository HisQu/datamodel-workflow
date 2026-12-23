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
from dmw.accounts.domain.permission_sets import PROJECT_GROUP_GRANTS_MARK, SystemGroup
from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.project_lifecycle import ProjectEvent
from dmw.accounts.domain.project_settings import new_members_join
from dmw.accounts.domain.rule_history import PageRuleFacts, RuleRecordChange, named_groups
from dmw.accounts.services.shared_lookups import existing_project
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence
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

    async def rule_facts(
        self, principal: Principal, project_id: ProjectId, page: Sequence[PermissionEvent]
    ) -> PageRuleFacts:
        """What `page`, a run of the project's `history`, says about its rules: each rules
        record's rules before and after and its groups' names then (walk 4 of 17 Nov), and which
        removals were of the group new members joined (walk 6). Reads bounded by the page
        (`page_rule_facts`). Needs `manage_members`."""
        await self._require_may_read(principal, project_id)
        return await page_rule_facts(self._storage.permission_events, project_id, page)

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
        view_from = await storage.permission_migrations.applied_at(PROJECT_GROUP_GRANTS_MARK)
        return group_permissions_at(
            project_id,
            [*events, *installation],
            at,
            everyone=everyone,
            project_groups_view=view_from is not None and at >= view_from,
        )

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
    (`PermissionEventRecords`), each through an index."""

    async def settings_record_before(
        self, project_id: ProjectId, before: PermissionEventId
    ) -> PermissionEvent | None: ...

    async def group_name_at(
        self, project_id: ProjectId, group_id: GroupId, *, through: PermissionEventId
    ) -> str | None: ...

    async def removals(
        self, project_id: ProjectId | None, group_ids: Collection[GroupId]
    ) -> dict[GroupId, PermissionEvent]: ...


async def page_rule_facts(
    history: RuleHistoryReads, project_id: ProjectId, page: Sequence[PermissionEvent]
) -> PageRuleFacts:
    """What `page`, a run of the project's events in recorded order, says about its rules, with
    work bounded by the page, never by the history (Sol, 17 Nov): if it holds a rules record or
    a group's removal, one read of the rules record before it and one of the removals of the
    groups its rules name (it scans the project's removal events, which are few); then for
    each rules record one read per group its rules before and after name (today at most two),
    for the name it had then. A page with neither reads nothing more."""
    if not any(event.settings is not None or _removed_group(event) for event in page):
        return PageRuleFacts(changes={}, new_member_group_removals=frozenset())
    previous = await history.settings_record_before(project_id, page[0].id)
    rules = previous.settings.settings if previous and previous.settings else None
    every = [rules] + [event.settings.settings for event in page if event.settings is not None]
    named = frozenset().union(*(named_groups(each) for each in every if each is not None))
    removals = await history.removals(project_id, named)
    changes: dict[PermissionEventId, RuleRecordChange] = {}
    joined_readers: set[PermissionEventId] = set()
    for event in page:
        if event.settings is not None:
            after = event.settings.settings
            changes[event.id] = await rule_record_change(
                history, project_id, event.id, before=rules, after=after, removals=removals
            )
            rules = after
        elif (removed := _removed_group(event)) is not None and rules is not None:
            if rules.new_member_group == removed:
                joined_readers.add(event.id)
    return PageRuleFacts(changes=changes, new_member_group_removals=frozenset(joined_readers))


def _removed_group(event: PermissionEvent) -> GroupId | None:
    """The group `event` removed, where it is a group's removal."""
    if event.change is PermissionChange.GROUP_REMOVED and event.group_change is not None:
        return event.group_change.group_id
    return None


async def rule_record_change(  # noqa: PLR0913 - one record, by keyword
    history: RuleHistoryReads,
    project_id: ProjectId,
    record: PermissionEventId,
    *,
    before: ProjectSettings | None,
    after: ProjectSettings,
    removals: Mapping[GroupId, PermissionEvent],
) -> RuleRecordChange:
    """One rules record's change, the rules before and after it as they acted then
    (`new_members_join`, with the groups `removals` removed before it): one indexed read per
    group they name, for its last name by `record`; a group no event named is left out."""
    gone = {group for group, removal in removals.items() if removal.id.value < record.value}
    named = named_groups(after) | (frozenset() if before is None else named_groups(before))
    names: dict[GroupId, str] = {}
    for group_id in sorted(named, key=str):
        name = await history.group_name_at(project_id, group_id, through=record)
        if name is not None:
            names[group_id] = name
    return RuleRecordChange(
        before=None if before is None else new_members_join(before, gone),
        after=new_members_join(after, gone),
        group_names=names,
    )
