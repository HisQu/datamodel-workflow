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

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from dmw.accounts.domain.identifiers import CuratorAssignmentId, GroupId, PermissionEventId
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


LIFECYCLE_CHANGES: Final = frozenset(
    {
        PermissionChange.PROJECT_DELETED,
        PermissionChange.PROJECT_RESTORED,
        PermissionChange.PROJECT_PURGED,
    }
)
"""The changes a project's lifecycle records (F121)."""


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
class PermissionEvent:
    """One grant, revocation or rule change in one project. Immutable once recorded."""

    id: PermissionEventId
    """A UUIDv7: events sort in the order they were recorded."""
    project_id: ProjectId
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
    """The permissions of one project as they stood at one time."""

    project_id: ProjectId
    at: datetime
    roles: Mapping[UserId, ProjectRole]
    curations: tuple[HeldCuration, ...]

    def curators_of(self, item_kind: ItemKindName, item_id: ItemId) -> frozenset[UserId]:
        """Members whose scopes covered the item then (scopes add up, Q-29)."""
        return frozenset(
            held.user_id
            for held in self.curations
            if held.user_id in self.roles and held.scope.covers(item_kind, item_id)
        )


def permissions_at(
    project_id: ProjectId, events: Iterable[PermissionEvent], at: datetime
) -> ProjectPermissions:
    """Replay the project's events up to and including `at`, in recorded order."""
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
    return ProjectPermissions(
        project_id=project_id,
        at=at,
        roles=roles,
        curations=tuple(curations.values()),
    )
