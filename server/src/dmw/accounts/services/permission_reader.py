"""`PermissionReader`: the records of groups as permission sets read as one `PermissionState`
(permissions revision 3, accepted by Johannes on 1 Nov 2026).

`whole` reads everything: for the access lists, every write's checks and the migration's proof.
`for_person` reads only what one person's question needs: their groups, the installation's
groups around them, the project's inclusions of those, and their item curations; every
permission check uses it.

The installation's Administrators are the accounts whose role is administrator, the
installation's own included (one owner, the account, which sessions carry); Everyone is every
account. Neither has member records.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permission_sets import Grant, Permission, SystemGroup
from dmw.accounts.domain.permission_state import PermissionState
from dmw.accounts.domain.users import AccountRole

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_state import GroupPermissions
    from dmw.accounts.domain.projects import CurationScope
    from dmw.accounts.domain.values import ItemKindName
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.kernel.ids import ProjectId, UserId


@final
class PermissionReader:
    __slots__ = ("_storage",)

    def __init__(self, storage: AccountRecords) -> None:
        self._storage = storage

    async def whole(self, *, item_curations_in: ProjectId | None = None) -> PermissionState:
        """Every group, its grants and members, every inclusion and order; item curators of
        one project only, where a caller needs them."""
        storage = self._storage
        groups = await storage.groups.list_all()
        members: dict[GroupId, frozenset[UserId]] = {group.id: frozenset() for group in groups}
        for member in await storage.group_members.list_for(group.id for group in groups):
            members[member.group_id] = members[member.group_id] | {member.user_id}
        permissions = await storage.group_permissions.list_all()
        administrators = _administrators(permissions)
        if administrators is not None:
            installation = await storage.users.find_installation()
            accounts = [*await storage.users.list_all(), *([installation] if installation else [])]
            members[administrators] = frozenset(
                user.id for user in accounts if user.account_role is AccountRole.ADMINISTRATOR
            )
        return PermissionState(
            groups={group.id: group for group in groups},
            permissions={record.group_id: record for record in permissions},
            members=members,
            inclusions={
                (inclusion.project_id, inclusion.group_id): inclusion
                for inclusion in await storage.group_inclusions.list_all()
            },
            orders={order.project_id: order for order in await storage.group_orders.list_all()},
            item_curations=await self._item_curations(item_curations_in),
        )

    async def for_person(
        self,
        user_id: UserId,
        *,
        administrator: bool,
        project_id: ProjectId | None,
        with_item_curations: bool,
    ) -> PermissionState:
        """What decides one person's questions in the installation or in one project."""
        storage = self._storage
        direct = await storage.group_members.groups_of(user_id)
        installation = await storage.groups.list_installation_groups()
        own_in_project = (
            [
                group
                for group in await storage.groups.list_by_ids(direct)
                if group.project_id == project_id
            ]
            if project_id is not None and direct
            else []
        )
        groups: dict[GroupId, Group] = {
            group.id: group for group in (*installation, *own_in_project)
        }
        permissions = await storage.group_permissions.list_for(groups)
        members = {group_id: frozenset({user_id}) for group_id in direct if group_id in groups}
        administrators = _administrators(permissions)
        if administrator and administrators is not None:
            members[administrators] = frozenset({user_id})
        inclusions = (
            await storage.group_inclusions.list_for_groups(project_id, (g.id for g in installation))
            if project_id is not None and installation
            else []
        )
        return PermissionState(
            groups=groups,
            permissions={record.group_id: record for record in permissions},
            members=members,
            inclusions={(record.project_id, record.group_id): record for record in inclusions},
            orders={},
            item_curations=await self._item_curations(project_id, user_id=user_id)
            if with_item_curations
            else {},
        )

    async def holders_in(
        self, project_id: ProjectId, grant: Grant, *, state: PermissionState | None = None
    ) -> frozenset[UserId]:
        """Every account that holds `grant` in the project through its groups, with View, as
        the permission check counts it; the installation's account left out. `state` is a
        read the caller holds, so its other answers come from the same moment."""
        state = state if state is not None else await self.whole()
        view = Grant(Permission.VIEW)
        return frozenset(
            user.id
            for user in await self._storage.users.list_all()
            if (holdings := state.project_holdings(user.id, project_id)).holders(view)
            and holdings.holders(grant)
        )

    async def may_curate_items(
        self, project_id: ProjectId, user_id: UserId, *, state: PermissionState | None = None
    ) -> bool:
        """Whether the person can be made the curator of single items there: their groups let
        them view the project (FR-ACCESS-3). Assigning checks it, the access panel says it."""
        return user_id in await self.holders_in(project_id, Grant(Permission.VIEW), state=state)

    async def kind_curators(self, project_id: ProjectId) -> dict[ItemKindName, frozenset[UserId]]:
        """For each item kind a group lets someone curate in the project, who: with View there,
        as the permission check counts them."""
        state = await self.whole()
        view = Grant(Permission.VIEW)
        curators: dict[ItemKindName, set[UserId]] = {}
        installation = await self._storage.users.find_installation()
        # The installation curates its own project's kinds too, as the process graph says.
        accounts = [
            *await self._storage.users.list_all(),
            *([installation] if installation else []),
        ]
        for user in accounts:
            holdings = state.project_holdings(user.id, project_id)
            if not holdings.holders(view):
                continue
            for holding in holdings.holdings:
                for grant in holding.grants:
                    if grant.permission is Permission.CURATE and grant.kind is not None:
                        curators.setdefault(grant.kind, set()).add(user.id)
        return {kind: frozenset(users) for kind, users in curators.items()}

    async def viewable_projects(self, user_id: UserId) -> frozenset[ProjectId]:
        """The projects where the person may view, through any of their groups: the project
        list of someone who isn't an administrator."""
        storage = self._storage
        direct = await storage.group_members.groups_of(user_id)
        installation = await storage.groups.list_installation_groups()
        own = (
            [group for group in await storage.groups.list_by_ids(direct) if group.project_id]
            if direct
            else []
        )
        groups = {group.id: group for group in (*installation, *own)}
        permissions = {
            record.group_id: record for record in await storage.group_permissions.list_for(groups)
        }
        members = {group_id: frozenset({user_id}) for group_id in direct if group_id in groups}
        alone = PermissionState(
            groups=groups, permissions=permissions, members=members, inclusions={}, orders={}
        )
        reaching = [g for g in alone.groups_reaching(user_id) if groups[g].project_id is None]
        inclusions = await storage.group_inclusions.list_of_groups(reaching) if reaching else []
        state = PermissionState(
            groups=groups,
            permissions=permissions,
            members=members,
            inclusions={(record.project_id, record.group_id): record for record in inclusions},
            orders={},
        )
        candidates = {group.project_id for group in own if group.project_id is not None} | {
            record.project_id for record in inclusions
        }
        view = Grant(Permission.VIEW)
        return frozenset(
            project_id
            for project_id in candidates
            if state.project_holdings(user_id, project_id).holders(view)
        )

    async def _item_curations(
        self, project_id: ProjectId | None, *, user_id: UserId | None = None
    ) -> dict[tuple[ProjectId, UserId], frozenset[CurationScope]]:
        """Curators of one item each (FR-ACCESS-3); kind-wide curation is a group's now."""
        if project_id is None:
            return {}
        found: dict[tuple[ProjectId, UserId], frozenset[CurationScope]] = {}
        for assignment in await self._storage.curator_assignments.list_for(
            project_id, user_id=user_id
        ):
            if assignment.scope.item_id is not None:
                key = (project_id, assignment.user_id)
                found[key] = found.get(key, frozenset()) | {assignment.scope}
        return found


def _administrators(permissions: list[GroupPermissions]) -> GroupId | None:
    for record in permissions:
        if record.system is SystemGroup.ADMINISTRATORS:
            return record.group_id
    return None
