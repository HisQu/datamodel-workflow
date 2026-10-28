"""`GroupAccess`: what permission groups grant (F18, built provisionally, awaiting
acceptance), the one reader that permission checks, project lists, the four-eyes count and
the server keys' users share."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import check_nameable, with_enclosing_groups, with_inner_groups

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.groups import Group, GroupGrant
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.projects import ProjectRole
    from dmw.accounts.persistence.ports.projects import (
        GroupGrantRecords,
        GroupMemberRecords,
        GroupRecords,
    )
    from dmw.kernel.ids import ProjectId, UserId


@final
class GroupAccess:
    __slots__ = ("_grants", "_groups", "_members")

    def __init__(
        self,
        groups: GroupRecords,
        members: GroupMemberRecords,
        grants: GroupGrantRecords,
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
        return await self.people_in(project_id, [grant.group_id for grant in grants])

    async def people_in(
        self, project_id: ProjectId, group_ids: Iterable[GroupId]
    ) -> frozenset[UserId]:
        """Everyone in these groups of the project, or in a group inside one of them."""
        named = list(group_ids)
        if not named:
            return frozenset()
        groups = await self._installation_groups_and(project_id)
        reached = with_inner_groups(named, groups)
        return frozenset(member.user_id for member in await self._members.list_for(reached))

    async def group_ids_of(self, user_id: UserId) -> frozenset[GroupId]:
        """The person's groups and every group they sit in."""
        direct = await self._members.groups_of(user_id)
        if not direct:
            return frozenset()
        groups = {group.id: group for group in await self._groups.list_installation_groups()}
        return with_enclosing_groups(direct, groups)

    async def require_nameable(
        self, project_id: ProjectId | None, group_ids: Iterable[GroupId]
    ) -> None:
        """Refuse groups a project's rule may not name (`check_nameable`); `project_id`
        None for the rules new projects start with."""
        named = list(group_ids)
        if named:
            found = {group.id: group for group in await self._groups.list_by_ids(named)}
            check_nameable(named, found, project_id)

    async def _grants_reaching(self, user_id: UserId) -> list[GroupGrant]:
        reaching = await self.group_ids_of(user_id)
        return await self._grants.list_for_groups(reaching) if reaching else []

    async def _installation_groups_and(self, project_id: ProjectId) -> dict[GroupId, Group]:
        groups = await self._groups.list_installation_groups()
        groups += await self._groups.list_project_groups(project_id)
        return {group.id: group for group in groups}
