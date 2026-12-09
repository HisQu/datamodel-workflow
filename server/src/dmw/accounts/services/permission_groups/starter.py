"""`StarterGroups`: the groups every new project starts with, and joining DMW's own groups
(permissions revision 3, GS-5; accepted by Johannes on 1 Nov 2026).

Administrators (View, Propose, Releases, Manage people and groups, Change rules, Delete),
Curators (Curate every kind), Contributors (View, Propose) and Readers (View), in that order.
The creator joins Administrators, and Curators where the installation says so
(`creator_curates`). Writing them follows the project's own record without a transaction: if a
write fails, the installation's Administrators, who manage every project, finish the setup.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.groups import Group, GroupMember, GroupName
from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.permission_history import GroupChangeRecord, PermissionChange
from dmw.accounts.domain.permission_sets import (
    ROLE_PRESETS,
    STARTER_GROUP_NAMES,
    Permission,
    SystemGroup,
    curating,
    grants_of,
)
from dmw.accounts.domain.permission_state import GroupOrder, GroupPermissions
from dmw.accounts.domain.projects import ProjectRole

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.accounts.domain.permission_sets import GrantSet
    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.ids import ProjectId, UserId

STARTER_GROUPS: Final = (
    SystemGroup.PROJECT_ADMINISTRATORS,
    SystemGroup.CURATORS,
    SystemGroup.CONTRIBUTORS,
    SystemGroup.READERS,
)


def starter_presets(curatable_kinds: frozenset[ItemKindName]) -> Mapping[SystemGroup, GrantSet]:
    """What each starter group of a new project allows (R3-2's table)."""
    return MappingProxyType(
        {
            SystemGroup.PROJECT_ADMINISTRATORS: ROLE_PRESETS[ProjectRole.PROJECT_ADMINISTRATOR]
            | grants_of(Permission.RELEASE),
            SystemGroup.CURATORS: curating(curatable_kinds) | grants_of(Permission.SEE_OTHERS_RUNS),
            SystemGroup.CONTRIBUTORS: ROLE_PRESETS[ProjectRole.CONTRIBUTOR],
            SystemGroup.READERS: ROLE_PRESETS[ProjectRole.READER],
        }
    )


@final
class StarterGroups:
    __slots__ = ("_clock", "_curatable_kinds", "_history", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        clock: Clock,
        history: PermissionHistoryService,
        curatable_kinds: frozenset[ItemKindName],
    ) -> None:
        self._storage = storage
        self._clock = clock
        self._history = history
        self._curatable_kinds = curatable_kinds

    async def make(self, project_id: ProjectId, *, creator: UserId, creator_curates: bool) -> None:
        """The new project's starter groups and order, with its creator in them."""
        now = self._clock.now()
        presets = starter_presets(self._curatable_kinds)
        made: dict[SystemGroup, GroupId] = {}
        for system in STARTER_GROUPS:
            group = Group(
                id=GroupId.generate(),
                name=GroupName(STARTER_GROUP_NAMES[system]),
                project_id=project_id,
                parent_id=None,
                created_by=creator,
                created_at=now,
            )
            await self._storage.groups.insert(group)
            await self._storage.group_permissions.insert(
                GroupPermissions(
                    group_id=group.id,
                    project_id=project_id,
                    system=system,
                    grants=presets[system],
                    changed_by=creator,
                    changed_at=now,
                )
            )
            await self._history.group_recorded(
                project_id,
                PermissionChange.GROUP_MADE,
                GroupChangeRecord(
                    group_id=group.id, group_name=group.name.text, grants=presets[system]
                ),
                actor=creator,
            )
            made[system] = group.id
        await self._storage.group_orders.insert(
            GroupOrder(
                project_id=project_id,
                group_ids=tuple(made[system] for system in STARTER_GROUPS),
                revision=1,
            )
        )
        await self.join(project_id, SystemGroup.PROJECT_ADMINISTRATORS, creator, actor=creator)
        if creator_curates:
            await self.join(project_id, SystemGroup.CURATORS, creator, actor=creator)

    async def join(
        self, project_id: ProjectId, system: SystemGroup, user_id: UserId, *, actor: UserId
    ) -> bool:
        """Put someone into one of the project's starter groups; False if they were in it, or
        the project has no such group."""
        group_id = await self.group_of(project_id, system)
        if group_id is None:
            return False
        member = GroupMember(
            group_id=group_id, user_id=user_id, added_by=actor, added_at=self._clock.now()
        )
        if not await self._storage.group_members.insert(member):
            return False
        group = await self._storage.groups.find(group_id)
        await self._history.group_recorded(
            project_id,
            PermissionChange.GROUP_MEMBER_ADDED,
            GroupChangeRecord(group_id=group_id, group_name=group.name.text if group else ""),
            actor=actor,
            user_id=user_id,
        )
        return True

    async def group_of(self, project_id: ProjectId, system: SystemGroup) -> GroupId | None:
        groups = await self._storage.groups.list_project_groups(project_id)
        records = await self._storage.group_permissions.list_for(group.id for group in groups)
        return next((record.group_id for record in records if record.system is system), None)
