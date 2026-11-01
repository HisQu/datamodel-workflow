"""The installation's own groups at its first start, and the record of the move to groups as
permission sets (permissions revision 3, R3-2 and R3-6; accepted by Johannes on 1 Nov 2026).

Administrators stand on top of the installation's list with every installation permission;
Everyone stands last, with "Create projects" where the configuration lets members create projects
(J-1). Both have identifiers derived from what they stand for, as the move made them in the
installations it moved, so a start stopped part way makes nothing twice.

`installation_groups` and `baseline_events` are pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.groups import Group, GroupName
from dmw.accounts.domain.identifiers import GroupId, PermissionEventId, derived_id
from dmw.accounts.domain.permission_history import (
    GroupChangeRecord,
    PermissionChange,
    PermissionEvent,
)
from dmw.accounts.domain.permission_sets import (
    INSTALLATION_PERMISSIONS,
    STARTER_GROUP_NAMES,
    Permission,
    SystemGroup,
    grants_of,
)
from dmw.accounts.domain.permission_state import GroupOrder, GroupPermissions, PermissionState

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.permission_sets import GrantSet
    from dmw.kernel.ids import ProjectId, UserId

MIGRATION_NAME: Final = "permission_groups_r3"
"""The record that the installation holds groups as permission sets: written by the move in the
installations that had roles (7957a4150), and by every first start since."""


@dataclass(frozen=True, slots=True, kw_only=True)
class MigrationReport:
    """What the move reported where it mapped roles to groups; a first start maps nothing."""

    projects: int
    release_snapshots: tuple[ProjectId, ...]
    """Projects whose release roles weren't closed upwards: their releasers sit in a group of
    their own."""
    renamed_groups: tuple[GroupId, ...]
    """Groups the move made whose name was taken in their scope, so they carry a number."""


FIRST_START_REPORT: Final = MigrationReport(projects=0, release_snapshots=(), renamed_groups=())


def installation_groups(*, create_projects: bool, actor: UserId, at: datetime) -> PermissionState:
    """Administrators and Everyone, in that order. `actor` and `at` sign them."""
    administrators = derived_id(GroupId, "installation/administrators")
    everyone = derived_id(GroupId, "installation/everyone")
    sets: dict[GroupId, tuple[SystemGroup, GrantSet]] = {
        administrators: (SystemGroup.ADMINISTRATORS, grants_of(*INSTALLATION_PERMISSIONS)),
        everyone: (
            SystemGroup.EVERYONE,
            grants_of(Permission.CREATE_PROJECTS) if create_projects else frozenset(),
        ),
    }
    return PermissionState(
        groups={
            group_id: Group(
                id=group_id,
                name=GroupName(STARTER_GROUP_NAMES[system]),
                project_id=None,
                parent_id=None,
                created_by=actor,
                created_at=at,
            )
            for group_id, (system, _) in sets.items()
        },
        permissions={
            group_id: GroupPermissions(
                group_id=group_id,
                project_id=None,
                system=system,
                grants=grants,
                changed_by=actor,
                changed_at=at,
            )
            for group_id, (system, grants) in sets.items()
        },
        members={group_id: frozenset() for group_id in sets},
        inclusions={},
        orders={
            None: GroupOrder(project_id=None, group_ids=(administrators, everyone), revision=1)
        },
    )


def baseline_events(
    state: PermissionState, *, actor: UserId, at: datetime
) -> list[PermissionEvent]:
    """What the start made, as history events: each group with its set, so the permission
    history replays from it (Q-67). Each has the identifier the move gave it, so a start stopped
    part way records each once."""
    return [
        PermissionEvent(
            id=derived_id(PermissionEventId, f"baseline/group/{group.id}"),
            project_id=group.project_id,
            change=PermissionChange.GROUP_MADE,
            user_id=None,
            membership=None,
            curation=None,
            settings=None,
            actor=actor,
            at=at,
            reconstructed=True,
            group_change=GroupChangeRecord(
                group_id=group.id,
                group_name=group.name.text,
                parent_id=group.parent_id,
                grants=state.own_grants(group.id),
            ),
        )
        for group in state.groups.values()
    ]
