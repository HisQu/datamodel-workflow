"""`PermissionGroupService`: make, change and remove groups, and set what each allows
(permissions revision 3, GS-1 to GS-4; accepted by Johannes on 1 Nov 2026).

Each change asks the scope's manage permission, the rank in the scope's list, and the one
grant check over what anyone would newly hold (`GroupGuard`); then applies at once and is
recorded in the permission history.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.group_management import (
    check_grants_fit,
    check_nesting,
    check_reason,
)
from dmw.accounts.domain.groups import Group
from dmw.accounts.domain.identifiers import GroupId
from dmw.accounts.domain.permission_history import PermissionChange
from dmw.accounts.domain.permission_sets import (
    SystemGroup,
)
from dmw.accounts.domain.permission_state import (
    GroupPermissions,
    PermissionState,
)
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.services.permission_groups.guard import (
    GroupGuard,
    existing_group,
    group_not_found,
    group_record,
    name_taken,
    require_givable,
    require_rank,
    system_of,
)
from dmw.accounts.services.shared_lookups import (
    existing_project,
)

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import GroupName
    from dmw.accounts.domain.permission_sets import GrantSet
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId


_UNCHANGEABLE_SETS = frozenset({SystemGroup.ADMINISTRATORS})
_WITHOUT_MEMBERS = frozenset({SystemGroup.EVERYONE})


@final
class PermissionGroupService:
    __slots__ = ("_access", "_clock", "_guard", "_history", "_reader", "_storage")

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        reader: PermissionReader,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        events: EventBus,
    ) -> None:
        self._storage = storage
        self._reader = reader
        self._access = access
        self._clock = clock
        self._history = history
        self._guard = GroupGuard(
            storage=storage,
            reader=reader,
            access=access,
            clock=clock,
            events=events,
            history=history,
        )

    # ------------------------------------------------------------- the groups

    async def create(
        self,
        principal: Principal,
        name: GroupName,
        *,
        project_id: ProjectId | None,
        parent_id: GroupId | None,
        grants: GrantSet,
    ) -> Group:
        """A project's group, or an installation group, possibly inside another. It joins the
        bottom of its list, or sits right below its parent. Nobody is in it yet, so its set
        gives nobody anything until people join, which the grant check sees then."""
        await self._guard.require_scope(principal, project_id)
        if project_id is not None:
            await existing_project(self._storage.projects, project_id)
        check_grants_fit(grants, project_id=project_id, system=None)
        check_reason(grants, None)  # the server's keys go on afterwards, with a reason
        state = await self._reader.whole()
        now = self._clock.now()
        group = Group(
            id=GroupId.generate(),
            name=name,
            project_id=project_id,
            parent_id=parent_id,
            created_by=principal.user_id,
            created_at=now,
        )
        if parent_id is not None:
            require_rank(state, principal, parent_id, project_id=None)
            check_nesting(state, group)
        if not await self._storage.groups.insert(group):
            raise name_taken()
        await self._storage.group_permissions.insert(
            GroupPermissions(
                group_id=group.id,
                project_id=project_id,
                system=None,
                grants=grants,
                changed_by=principal.user_id,
                changed_at=now,
            )
        )
        await self._guard.append_to_order(state, project_id, group.id)
        await self._history.group_recorded(
            project_id,
            PermissionChange.GROUP_MADE,
            group_record(group, grants=grants),
            actor=principal.user_id,
        )
        return group

    async def change(
        self, principal: Principal, group_id: GroupId, *, name: GroupName, parent_id: GroupId | None
    ) -> Group:
        """Rename a group, or move an installation group into another or to the top. A move
        must be allowed at both places, and gives its people the new parent's set. DMW's own
        groups keep their names, which the screens show in each person's language (PV3-8)."""
        state = await self._reader.whole()
        current = existing_group(state, group_id)
        await self._guard.require_scope(principal, current.project_id)
        require_rank(state, principal, group_id, project_id=current.project_id)
        if system_of(state, group_id) is not None and name.key != current.name.key:
            raise invalid_value(
                field="name", rule="system_group", message="DMW's own groups keep their names."
            )
        changed = Group(
            id=current.id,
            name=name,
            project_id=current.project_id,
            parent_id=parent_id,
            created_by=current.created_by,
            created_at=current.created_at,
        )
        if parent_id != current.parent_id:
            if parent_id is not None:
                require_rank(state, principal, parent_id, project_id=None)
            check_nesting(state, changed)
            after = PermissionState(
                groups={**state.groups, group_id: changed},
                permissions=state.permissions,
                members=state.members,
                inclusions=state.inclusions,
                orders=state.orders,
            )
            require_givable(state, after, state.people_in(group_id), principal)
        siblings = (g for g in state.groups.values() if g.project_id == current.project_id)
        if any(other.id != group_id and other.name.key == name.key for other in siblings):
            raise name_taken()
        if not await self._storage.groups.replace(changed):
            raise group_not_found()
        if parent_id != current.parent_id:
            await self._guard.access_changed(state, group_id, actor=principal.user_id)
        await self._history.group_recorded(
            current.project_id,
            PermissionChange.GROUP_CHANGED,
            group_record(changed),
            actor=principal.user_id,
        )
        return changed

    async def delete(self, principal: Principal, group_id: GroupId) -> None:
        """Remove a group, its members, its set and every project's inclusion of it. DMW's own
        groups stay, and so does a group with groups inside it. From its recorded removal on,
        the group is gone for every reader (`removals`), its rows deleted after it."""
        state = await self._reader.whole()
        group = existing_group(state, group_id)
        await self._guard.require_scope(principal, group.project_id)
        require_rank(state, principal, group_id, project_id=group.project_id)
        if system_of(state, group_id) is not None:
            raise invalid_value(
                field="group_id", rule="system_group", message="DMW keeps this group."
            )
        if any(other.parent_id == group_id for other in state.groups.values()):
            raise invalid_value(
                field="group_id",
                rule="has_inner_groups",
                message="Move or remove the groups inside this group first.",
            )
        # The removal is recorded first, so the history never names a group gone unrecorded;
        # a deletion stopped after it is retried by removing what is left, recorded once.
        events = self._storage.permission_events
        if group_id not in await events.removals(group.project_id, {group_id}):
            await self._history.group_recorded(
                group.project_id,
                PermissionChange.GROUP_REMOVED,
                group_record(group),
                actor=principal.user_id,
            )
        await self._storage.group_inclusions.delete_all_of(group_id)
        await self._storage.group_members.delete_all_in(group_id)
        await self._storage.group_permissions.delete(group_id)
        await self._storage.groups.delete(group_id)
        await self._guard.access_changed(state, group_id, actor=principal.user_id)

    async def set_grants(
        self, principal: Principal, group_id: GroupId, grants: GrantSet, *, reason: str | None
    ) -> None:
        """Replace the group's own set. Switching on the server's keys needs a reason."""
        state = await self._reader.whole()
        group = existing_group(state, group_id)
        system = system_of(state, group_id)
        await self._guard.require_scope(principal, group.project_id)
        require_rank(state, principal, group_id, project_id=group.project_id)
        if system in _UNCHANGEABLE_SETS:
            raise invalid_value(
                field="grants",
                rule="fixed_grants",
                message="The installation's Administrators hold every installation permission.",
            )
        check_grants_fit(grants, project_id=group.project_id, system=system)
        before = state.own_grants(group_id)
        check_reason(grants - before, reason)
        after = state.with_grants(group_id, grants)
        require_givable(state, after, await self._guard.people_of(state, group_id), principal)
        await self._storage.group_permissions.set_grants(
            group_id, grants, changed_by=principal.user_id, changed_at=self._clock.now()
        )
        await self._guard.access_changed(state, group_id, actor=principal.user_id)
        await self._history.group_recorded(
            group.project_id,
            PermissionChange.GROUP_GRANTS_CHANGED,
            group_record(group, grants=grants, reason=reason),
            actor=principal.user_id,
        )
