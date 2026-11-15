"""Which project permissions existed when (Q-67): an append-only history of grants,
revocations and rule changes (ST-1), and the pure fold that answers "who held what at
time T".

Memberships and curator assignments themselves are current state and may be deleted; the
history is never changed. Earlier review decisions keep counting after a revocation
("what's done is done"); the history says what the reviewer held when deciding.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.permission_sets import (
    ROLE_PRESETS,
    Grant,
    GrantSet,
    Override,
    Permission,
    curating,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from dmw.accounts.domain.identifiers import (
        CuratorAssignmentId,
        GroupId,
        JoinLinkId,
        PermissionEventId,
    )
    from dmw.accounts.domain.project_settings import ProjectSettingsChange
    from dmw.accounts.domain.projects import CurationScope, ProjectRole
    from dmw.accounts.domain.users import AccountState
    from dmw.accounts.domain.values import ItemKindName
    from dmw.kernel.ids import ItemId, ProjectId, UserId


class PermissionChange(StrEnum):
    MEMBERSHIP_GRANTED = "membership_granted"
    PROJECT_ROLE_CHANGED = "project_role_changed"
    MEMBERSHIP_REVOKED = "membership_revoked"
    CURATION_GRANTED = "curation_granted"
    CURATION_REVOKED = "curation_revoked"
    PROJECT_SETTINGS_CHANGED = "project_settings_changed"
    """The project's rules were set or changed (accounts.md ST-1)."""
    GROUP_ROLE_GRANTED = "group_role_granted"
    """The project gave a group a role (F18, built provisionally)."""
    GROUP_ROLE_CHANGED = "group_role_changed"
    GROUP_ROLE_REVOKED = "group_role_revoked"
    GROUP_CURATION_CHANGED = "group_curation_changed"
    """The item kinds a group curates in the project changed (F133); none once taken."""
    PROJECT_DELETED = "project_deleted"
    """Someone deleted the project; an administrator can restore it (F121)."""
    PROJECT_RESTORED = "project_restored"
    PROJECT_PURGED = "project_purged"
    """The project's data was erased for good."""
    # Groups as permission sets (permissions revision 3, accepted by Johannes on 1 Nov 2026).
    # An installation group's own changes have no project: every project including it sees them.
    GROUP_MADE = "group_made"
    GROUP_CHANGED = "group_changed"
    """Renamed, or moved into another installation group or to the top."""
    GROUP_REMOVED = "group_removed"
    GROUP_GRANTS_CHANGED = "group_grants_changed"
    """The group's own set, from then on."""
    GROUP_MEMBER_ADDED = "group_member_added"
    GROUP_MEMBER_REMOVED = "group_member_removed"
    GROUP_INCLUDED = "group_included"
    """The project included an installation group, with its overrides there."""
    GROUP_OVERRIDES_CHANGED = "group_overrides_changed"
    GROUP_EXCLUDED = "group_excluded"
    GROUP_ORDER_CHANGED = "group_order_changed"
    """A scope's list, from then on; it decides management only."""
    JOIN_LINK_MADE = "join_link_made"
    """Someone made a link into the group (#192.2); each use is a `GROUP_MEMBER_ADDED` that
    names the link."""
    JOIN_LINK_REVOKED = "join_link_revoked"


LIFECYCLE_CHANGES: Final = frozenset(
    {
        PermissionChange.PROJECT_DELETED,
        PermissionChange.PROJECT_RESTORED,
        PermissionChange.PROJECT_PURGED,
    }
)
"""The changes a project's lifecycle records (F121)."""

GROUP_SET_CHANGES: Final = frozenset(
    {
        PermissionChange.GROUP_MADE,
        PermissionChange.GROUP_CHANGED,
        PermissionChange.GROUP_REMOVED,
        PermissionChange.GROUP_GRANTS_CHANGED,
        PermissionChange.GROUP_MEMBER_ADDED,
        PermissionChange.GROUP_MEMBER_REMOVED,
        PermissionChange.GROUP_INCLUDED,
        PermissionChange.GROUP_OVERRIDES_CHANGED,
        PermissionChange.GROUP_EXCLUDED,
        PermissionChange.JOIN_LINK_MADE,
        PermissionChange.JOIN_LINK_REVOKED,
    }
)
"""The changes of groups as permission sets that carry a `GroupChangeRecord`."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MembershipGrant:
    """What a membership event says: the project role held from then on."""

    role: ProjectRole


@dataclass(frozen=True, slots=True, kw_only=True)
class CurationGrant:
    """What a curation event is about: one curator assignment and its scope."""

    assignment_id: CuratorAssignmentId
    scope: CurationScope


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupRoleRecord:
    """What a group event is about: the group, its name then, and the role from then on
    (None once revoked)."""

    group_id: GroupId
    group_name: str
    role: ProjectRole | None


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupCurationRecord:
    """What a group curation event says: the group, its name then, and the kinds it curates
    from then on (empty once taken). A review decision's `group:<id>:<kind>` grant points
    here."""

    group_id: GroupId
    group_name: str
    kinds: frozenset[ItemKindName]


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupChangeRecord:
    """What a group event of permissions revision 3 says: the group, its name and parent then,
    and, as the change has them, its set or the project's overrides from then on, and the
    reason given (the server's keys need one)."""

    group_id: GroupId
    group_name: str
    parent_id: GroupId | None = None
    grants: GrantSet | None = None
    overrides: Mapping[Grant, Override] | None = None
    reason: str | None = None
    join_link_id: JoinLinkId | None = None
    """The join link made, revoked or joined through (#192.2)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PermissionEvent:
    """One grant, revocation or rule change in one project, or in the installation's groups.
    Immutable once recorded."""

    id: PermissionEventId
    """A UUIDv7: events sort in the order they were recorded."""
    project_id: ProjectId | None
    """None for a change of an installation group itself (permissions revision 3)."""
    change: PermissionChange
    user_id: UserId | None
    """Whose permission changed; None for a rule change, which concerns everyone."""
    membership: MembershipGrant | None
    """For `MEMBERSHIP_GRANTED` and `PROJECT_ROLE_CHANGED`."""
    curation: CurationGrant | None
    """For `CURATION_GRANTED` and `CURATION_REVOKED`."""
    settings: ProjectSettingsChange | None
    """For `PROJECT_SETTINGS_CHANGED`."""
    group: GroupRoleRecord | None = None
    """For the `GROUP_ROLE_…` changes. `permissions_at` replays people's own roles and
    curations only; what groups held is in these events (F18 seam)."""
    group_curation: GroupCurationRecord | None = None
    """For `GROUP_CURATION_CHANGED`."""
    group_change: GroupChangeRecord | None = None
    """For the group changes of permissions revision 3."""
    order: tuple[GroupId, ...] | None = None
    """For `GROUP_ORDER_CHANGED`."""
    actor: UserId | None
    """Who made the change; None only for events reconstructed from older records."""
    at: datetime
    reconstructed: bool
    """Rebuilt from a membership or assignment that existed before the history did."""


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountStateChange:
    """An installation permission transition: an account moved into `state`. Recorded in
    the same append-only history as the projects' events."""

    id: PermissionEventId
    """A UUIDv7: changes sort in the order they were recorded."""
    user_id: UserId
    actor: UserId
    at: datetime
    previous_state: AccountState | None
    """None when the account was made."""
    state: AccountState


@dataclass(frozen=True, slots=True, kw_only=True)
class HeldCuration:
    assignment_id: CuratorAssignmentId
    user_id: UserId
    scope: CurationScope


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectPermissions:
    """The permissions of one project as they stood at one time: what each person held there,
    and who curated single items. Everyone's grants count for every account, so they are
    given apart (`everyone`), not person by person."""

    project_id: ProjectId
    at: datetime
    held: Mapping[UserId, GrantSet]
    curations: tuple[HeldCuration, ...]
    everyone: GrantSet = frozenset()

    def curators_of(self, item_kind: ItemKindName, item_id: ItemId) -> frozenset[UserId]:
        """Who could review the item then: Curate for its kind or the item itself, with View
        (scopes add up, Q-29)."""
        view = Grant(Permission.VIEW)
        curate = Grant(Permission.CURATE, item_kind)
        people = set(self.held) | {curation.user_id for curation in self.curations}
        held = {user_id: self.held.get(user_id, frozenset()) | self.everyone for user_id in people}
        viewing = {user_id for user_id, grants in held.items() if view in grants}
        by_kind = {user_id for user_id in viewing if curate in held[user_id]}
        by_item = {
            held.user_id
            for held in self.curations
            if held.user_id in viewing and held.scope.covers(item_kind, item_id)
        }
        return frozenset(by_kind | by_item)


def permissions_at(
    project_id: ProjectId, events: Iterable[PermissionEvent], at: datetime
) -> ProjectPermissions:
    """Replay the project's role and curation events up to and including `at`, in recorded
    order: the history before groups as permission sets. A role held is its preset's grants,
    a kind-wide curation Curate for that kind (the migration's mapping)."""
    roles: dict[UserId, ProjectRole] = {}
    curations: dict[CuratorAssignmentId, HeldCuration] = {}
    for event in sorted(events, key=lambda event: event.id.value):
        if event.project_id != project_id or event.at > at or event.user_id is None:
            continue
        match event.change:
            case PermissionChange.MEMBERSHIP_GRANTED | PermissionChange.PROJECT_ROLE_CHANGED:
                if event.membership is not None:
                    roles[event.user_id] = event.membership.role
            case PermissionChange.MEMBERSHIP_REVOKED:
                roles.pop(event.user_id, None)
            case PermissionChange.CURATION_GRANTED:
                if event.curation is not None:
                    curations[event.curation.assignment_id] = HeldCuration(
                        assignment_id=event.curation.assignment_id,
                        user_id=event.user_id,
                        scope=event.curation.scope,
                    )
            case PermissionChange.CURATION_REVOKED:
                if event.curation is not None:
                    curations.pop(event.curation.assignment_id, None)
    held: dict[UserId, GrantSet] = {}
    for user_id, role in roles.items():
        kinds = {
            curation.scope.item_kind
            for curation in curations.values()
            if curation.user_id == user_id and curation.scope.item_id is None
        }
        held[user_id] = ROLE_PRESETS[role] | curating(kinds)
    return ProjectPermissions(
        project_id=project_id,
        at=at,
        held=held,
        curations=tuple(c for c in curations.values() if c.scope.item_id is not None),
    )
