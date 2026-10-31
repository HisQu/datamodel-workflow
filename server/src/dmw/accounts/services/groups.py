"""Permission groups (F18, built provisionally, awaiting acceptance): set up groups, put
people in them, and give a group a role and curation in a project.

Administrators manage installation groups (`manage_accounts`); a project's administrators
manage its own groups and which groups hold which role there (`manage_members`), and those
who manage its curators which kinds a group curates (`manage_curators`, F133). Every change
of a group's role or curation is recorded in the project's permission history. What a
person then holds is `GroupAccess`'s answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.groups import (
    Group,
    GroupCuration,
    GroupGrant,
    GroupMember,
    check_grantable,
    check_parent,
    with_inner_groups,
)
from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.permission_history import (
    GroupCurationRecord,
    GroupRoleRecord,
    PermissionChange,
)
from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    existing_user,
    not_found,
)

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import GroupName
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.projects import ProjectRole
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.kernel.errors import DmwError
    from dmw.kernel.ids import ProjectId, UserId


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupView:
    """A group with the people put into it themselves."""

    group: Group
    members: tuple[User, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ProjectGroup:
    """A group as one project's members section shows it: a group the project gives a role,
    or one of the project's own groups that holds none yet."""

    group: Group
    role: ProjectRole | None
    curated_kinds: frozenset[ItemKindName]
    """The item kinds the project lets the group curate (F133)."""
    members: tuple[User, ...]
    """The people put into the group themselves."""
    people_reached: tuple[User, ...]
    """Everyone the role and curation reach: the members, and those of the groups inside."""


@final
class GroupService:
    __slots__ = ("_access", "_clock", "_history", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
    ) -> None:
        self._storage = storage
        self._access = access
        self._clock = clock
        self._history = history

    # ------------------------------------------------------------- the groups

    async def installation_groups(self, principal: Principal) -> list[GroupView]:
        """Every installation group with its members. Administrators only."""
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        return await self._views(await self._storage.groups.list_installation_groups())

    async def create(
        self,
        principal: Principal,
        name: GroupName,
        *,
        project_id: ProjectId | None,
        parent_id: GroupId | None,
    ) -> Group:
        """An installation group (`project_id` None), possibly inside another, or one
        project's own group."""
        group = Group(
            id=GroupId.generate(),
            name=name,
            project_id=project_id,
            parent_id=parent_id,
            created_by=principal.user_id,
            created_at=self._clock.now(),
        )
        await self._require_manage(principal, group)
        if project_id is not None:
            await existing_project(self._storage.projects, project_id)
        await self._check_parent(group)
        if not await self._storage.groups.insert(group):
            raise _name_taken()
        return group

    async def change(
        self, principal: Principal, group_id: GroupId, *, name: GroupName, parent_id: GroupId | None
    ) -> Group:
        """Rename a group, or move an installation group into another or to the top."""
        current = await self._existing(group_id)
        await self._require_manage(principal, current)
        changed = Group(
            id=current.id,
            name=name,
            project_id=current.project_id,
            parent_id=parent_id,
            created_by=current.created_by,
            created_at=current.created_at,
        )
        await self._check_parent(changed)
        siblings = await self._scope_groups(current.project_id)
        if any(other.id != group_id and other.name.key == name.key for other in siblings):
            raise _name_taken()
        if not await self._storage.groups.replace(changed):
            raise _group_not_found()
        return changed

    async def delete(self, principal: Principal, group_id: GroupId) -> None:
        """Remove a group, its members and the roles projects give it. A group with groups
        inside it stays until they are moved or removed."""
        group = await self._existing(group_id)
        await self._require_manage(principal, group)
        if await self._storage.groups.count_inside(group_id) > 0:
            raise invalid_value(
                field="group_id",
                rule="has_inner_groups",
                message="Move or remove the groups inside this group first.",
            )
        for grant in await self._storage.group_grants.list_for_groups([group_id]):
            await self._take_role(grant.project_id, group, actor=principal.user_id)
        for curation in await self._storage.group_curations.list_for_groups([group_id]):
            await self._put_curation(
                curation.project_id, group, frozenset(), actor=principal.user_id
            )
        await self._storage.group_members.delete_all_in(group_id)
        await self._storage.groups.delete(group_id)

    # ------------------------------------------------------------ the members

    async def add_member(self, principal: Principal, group_id: GroupId, user_id: UserId) -> None:
        group = await self._existing(group_id)
        await self._require_manage(principal, group)
        await existing_user(self._storage.users, user_id)
        member = GroupMember(
            group_id=group_id,
            user_id=user_id,
            added_by=principal.user_id,
            added_at=self._clock.now(),
        )
        if not await self._storage.group_members.insert(member):
            raise already_exists(
                ResourceKindName.GROUP_MEMBER, "This person is in the group already."
            )

    async def remove_member(self, principal: Principal, group_id: GroupId, user_id: UserId) -> None:
        group = await self._existing(group_id)
        await self._require_manage(principal, group)
        if not await self._storage.group_members.delete(group_id, user_id):
            raise not_found(ResourceKindName.GROUP_MEMBER, "This person is not in the group.")

    # ------------------------------------------------------ roles in a project

    async def project_groups(
        self, principal: Principal, project_id: ProjectId
    ) -> list[ProjectGroup]:
        """The groups the project gives a role, and its own groups. Needs `read_project`."""
        await self._access.require(principal, Action.READ_PROJECT, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        grants = {
            grant.group_id: grant
            for grant in await self._storage.group_grants.list_for_project(project_id)
        }
        curations = {
            curation.group_id: curation.kinds
            for curation in await self._storage.group_curations.list_for_project(project_id)
        }
        groups = {group.id: group for group in await self._scope_groups(None)}
        groups |= {group.id: group for group in await self._scope_groups(project_id)}
        shown = [
            group
            for group in groups.values()
            if group.id in grants or group.id in curations or group.project_id == project_id
        ]
        reached = {group.id: with_inner_groups([group.id], groups) for group in shown}
        group_members = await self._storage.group_members.list_for(
            frozenset().union(*reached.values())
        )
        users = await self._storage.users.find_by_ids(member.user_id for member in group_members)

        def people_in(group_ids: frozenset[GroupId]) -> tuple[User, ...]:
            ids = {member.user_id for member in group_members if member.group_id in group_ids}
            return tuple(
                sorted((users[user_id] for user_id in ids if user_id in users), key=_by_name)
            )

        return [
            ProjectGroup(
                group=group,
                role=grants[group.id].role if group.id in grants else None,
                curated_kinds=curations.get(group.id, frozenset()),
                members=people_in(frozenset({group.id})),
                people_reached=people_in(reached[group.id]),
            )
            for group in sorted(shown, key=lambda group: group.name.key)
        ]

    async def grantable(self, principal: Principal, project_id: ProjectId) -> list[Group]:
        """The groups the project could give a role: every installation group and its own."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        return await self._scope_groups(None) + await self._scope_groups(project_id)

    async def give_role(
        self, principal: Principal, project_id: ProjectId, group_id: GroupId, role: ProjectRole
    ) -> None:
        """Give the group a role in the project, or change the one it has."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        group = await self._existing(group_id)
        check_grantable(group, project_id)
        grant = GroupGrant(
            project_id=project_id,
            group_id=group_id,
            role=role,
            granted_by=principal.user_id,
            granted_at=self._clock.now(),
        )
        if await self._storage.group_grants.insert(grant):
            change = PermissionChange.GROUP_ROLE_GRANTED
        elif await self._storage.group_grants.change_role(project_id, group_id, role):
            change = PermissionChange.GROUP_ROLE_CHANGED
        else:
            raise _no_role()
        await self._history.group_role_recorded(
            project_id,
            change,
            GroupRoleRecord(group_id=group_id, group_name=group.name.text, role=role),
            actor=principal.user_id,
        )

    async def take_role(
        self, principal: Principal, project_id: ProjectId, group_id: GroupId
    ) -> None:
        """Take the group's role in the project away."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        await self._take_role(project_id, await self._existing(group_id), actor=principal.user_id)

    async def set_curation(
        self,
        principal: Principal,
        project_id: ProjectId,
        group_id: GroupId,
        kinds: frozenset[ItemKindName],
    ) -> None:
        """Let the group curate these item kinds in the project; none takes its curation."""
        await self._access.require(principal, Action.MANAGE_CURATORS, ProjectResource(project_id))
        await existing_project(self._storage.projects, project_id)
        group = await self._existing(group_id)
        check_grantable(group, project_id)
        current = await self._storage.group_curations.find(project_id, group_id)
        if kinds == (current.kinds if current is not None else frozenset()):
            raise invalid_value(
                field="kinds", rule="changed", message="The group curates these kinds already."
            )
        await self._put_curation(project_id, group, kinds, actor=principal.user_id)

    # ---------------------------------------------------------------- helpers

    async def _put_curation(
        self,
        project_id: ProjectId,
        group: Group,
        kinds: frozenset[ItemKindName],
        *,
        actor: UserId,
    ) -> None:
        """Write the group's curation, or take it when `kinds` is empty, and record it."""
        if kinds:
            await self._storage.group_curations.put(
                GroupCuration(
                    project_id=project_id,
                    group_id=group.id,
                    kinds=kinds,
                    granted_by=actor,
                    granted_at=self._clock.now(),
                )
            )
        else:
            await self._storage.group_curations.delete(project_id, group.id)
        await self._history.group_curation_recorded(
            project_id,
            GroupCurationRecord(group_id=group.id, group_name=group.name.text, kinds=kinds),
            actor=actor,
        )

    async def _take_role(self, project_id: ProjectId, group: Group, *, actor: UserId) -> None:
        if not await self._storage.group_grants.delete(project_id, group.id):
            raise _no_role()
        await self._history.group_role_recorded(
            project_id,
            PermissionChange.GROUP_ROLE_REVOKED,
            GroupRoleRecord(group_id=group.id, group_name=group.name.text, role=None),
            actor=actor,
        )

    async def _require_manage(self, principal: Principal, group: Group) -> None:
        if group.project_id is None:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        else:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(group.project_id)
            )

    async def _check_parent(self, group: Group) -> None:
        if group.parent_id is None:
            return
        parent = await self._storage.groups.find(group.parent_id)
        if parent is None:
            raise _group_not_found()
        groups = {item.id: item for item in await self._scope_groups(None)}
        check_parent(group, parent, groups)

    async def _scope_groups(self, project_id: ProjectId | None) -> list[Group]:
        if project_id is None:
            return await self._storage.groups.list_installation_groups()
        return await self._storage.groups.list_project_groups(project_id)

    async def _existing(self, group_id: GroupId) -> Group:
        group = await self._storage.groups.find(group_id)
        if group is None:
            raise _group_not_found()
        return group

    async def _views(self, groups: list[Group]) -> list[GroupView]:
        members = await self._storage.group_members.list_for(group.id for group in groups)
        users = await self._storage.users.find_by_ids(member.user_id for member in members)
        return [
            GroupView(
                group=group,
                members=tuple(
                    sorted(
                        (
                            users[member.user_id]
                            for member in members
                            if member.group_id == group.id and member.user_id in users
                        ),
                        key=_by_name,
                    )
                ),
            )
            for group in groups
        ]


def _by_name(user: User) -> str:
    return str(user.display_name).casefold()


def _group_not_found() -> DmwError:
    return not_found(ResourceKindName.GROUP, "No group has this ID.")


def _no_role() -> DmwError:
    return not_found(ResourceKindName.GROUP, "The project gives this group no role.")


def _name_taken() -> DmwError:
    return already_exists(ResourceKindName.GROUP, "A group of this name exists already here.")
