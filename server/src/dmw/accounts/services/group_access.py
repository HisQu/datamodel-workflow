"""`GroupAccess`: what permission groups grant (F18, built provisionally, awaiting
acceptance), the one reader that permission checks, project lists and the four-eyes count
share."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import with_enclosing_groups, with_inner_groups

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import Group, GroupGrant
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.projects import ProjectRole
    from dmw.accounts.persistence.groups import (
        GroupGrantRepository,
        GroupMemberRepository,
        GroupRepository,
    )
    from dmw.kernel.ids import ProjectId, UserId


@final
class GroupAccess:
    __slots__ = ("_grants", "_groups", "_members")

    def __init__(
        self,
        groups: GroupRepository,
        members: GroupMemberRepository,
        grants: GroupGrantRepository,
    ) -> None:
        self._groups = groups
        self._members = members
        self._grants = grants

    async def roles_in(self, project_id: ProjectId, user_id: UserId) -> list[ProjectRole]:
        """The roles the project gives the person's groups and the groups around them."""
        return [
            grant.role
            for grant in await self._grants_reaching(user_id)
            if grant.project_id == project_id
        ]

    async def project_ids_of(self, user_id: UserId) -> list[ProjectId]:
        """The projects that give one of the person's groups a role."""
        return sorted({grant.project_id for grant in await self._grants_reaching(user_id)}, key=str)

    async def people_with_roles(self, project_id: ProjectId) -> frozenset[UserId]:
        """Everyone a group grant of the project reaches."""
        grants = await self._grants.list_for_project(project_id)
        if not grants:
            return frozenset()
        groups = await self._installation_groups_and(project_id)
        reached = with_inner_groups((grant.group_id for grant in grants), groups)
        return frozenset(member.user_id for member in await self._members.list_for(reached))

    async def _grants_reaching(self, user_id: UserId) -> list[GroupGrant]:
        direct = await self._members.groups_of(user_id)
        if not direct:
            return []
        groups = {group.id: group for group in await self._groups.list_installation_groups()}
        return await self._grants.list_for_groups(with_enclosing_groups(direct, groups))

    async def _installation_groups_and(self, project_id: ProjectId) -> dict[GroupId, Group]:
        groups = await self._groups.list_installation_groups()
        groups += await self._groups.list_project_groups(project_id)
        return {group.id: group for group in groups}
