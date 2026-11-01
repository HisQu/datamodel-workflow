"""A `PermissionState` built in memory, group by group, for the pure tests of groups as
permission sets (permissions revision 3). Fictional names only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.groups import Group, GroupName
from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.permission_sets import grants_of
from dmw.accounts.domain.permission_state import GroupOrder, GroupPermissions, PermissionState
from dmw.kernel.ids import UserId

if TYPE_CHECKING:
    from dmw.accounts.domain.permission_sets import Permission, SystemGroup
    from dmw.kernel.ids import ProjectId

AT: Final = datetime(2026, 11, 1, tzinfo=UTC)
ACTOR: Final = UserId.generate()


class ScopeBuilder:
    """Builds one state: groups with their sets, members and orders."""

    def __init__(self) -> None:
        self.state = PermissionState(
            groups={}, permissions={}, members={}, inclusions={}, orders={}
        )

    def group(
        self,
        name: str,
        *grants: Permission,
        project: ProjectId | None = None,
        parent: GroupId | None = None,
        system: SystemGroup | None = None,
        people: tuple[UserId, ...] = (),
    ) -> GroupId:
        group = Group(
            id=GroupId.generate(),
            name=GroupName(name),
            project_id=project,
            parent_id=parent,
            created_by=ACTOR,
            created_at=AT,
        )
        self.state = self.state.with_group(
            group,
            GroupPermissions(
                group_id=group.id,
                project_id=project,
                system=system,
                grants=grants_of(*grants),
                changed_by=ACTOR,
                changed_at=AT,
            ),
        ).with_members(group.id, people)
        return group.id

    def order(self, project: ProjectId | None, *group_ids: GroupId) -> None:
        self.state = self.state.with_order(
            GroupOrder(project_id=project, group_ids=group_ids, revision=1)
        )
