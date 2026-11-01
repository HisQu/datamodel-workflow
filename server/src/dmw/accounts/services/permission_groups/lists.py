"""`GroupListService`: each scope's order, and the installation groups a project includes
with what it switches on or off there (permissions revision 3, GS-1, GS-3, PD-3 (b);
accepted by Johannes on 1 Nov 2026).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.group_management import (
    check_grants_fit,
    check_reason,
    check_reorder,
)
from dmw.accounts.domain.permission_history import PermissionChange
from dmw.accounts.domain.permission_sets import (
    Grant,
    SystemGroup,
    granted_here,
)
from dmw.accounts.domain.permission_state import (
    GroupInclusion,
)
from dmw.accounts.domain.permissions import Action, ProjectResource
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.services.permission_groups.guard import (
    GroupGuard,
    existing_group,
    group_record,
    is_administrator,
    reordered_meanwhile,
    require_givable,
    require_rank,
    system_of,
)
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    existing_project,
    not_found,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import Override
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId


@final
class GroupListService:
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

    # ------------------------------------------------------- order and inclusion

    async def reorder(
        self,
        principal: Principal,
        project_id: ProjectId | None,
        group_ids: Iterable[GroupId],
        *,
        revision: int,
    ) -> int:
        """Write the scope's whole list against its revision; the new revision. Only groups
        below the actor's highest move, so the order never gives anyone anything."""
        await self._guard.require_scope(principal, project_id)
        state = await self._reader.whole()
        new = check_reorder(
            state,
            project_id,
            group_ids,
            actor=principal.user_id,
            administrator=is_administrator(principal),
        )
        stored = state.orders.get(project_id)
        current = stored.revision if stored is not None else 0
        if revision != current or not await self._guard.store_order(project_id, new, current + 1):
            raise reordered_meanwhile()
        await self._history.order_recorded(project_id, new, actor=principal.user_id)
        return current + 1

    async def include(
        self,
        principal: Principal,
        project_id: ProjectId,
        group_id: GroupId,
        overrides: Mapping[Grant, Override],
        *,
        reason: str | None,
    ) -> None:
        """Include an installation group in the project, or change what it switched on or
        off there (PD-3 (b)). Its people newly hold what it then gives here."""
        resource = ProjectResource(project_id)
        await self._access.require(principal, Action.MANAGE_MEMBERS, resource)
        await existing_project(self._storage.projects, project_id)
        state = await self._reader.whole()
        group = existing_group(state, group_id)
        if group.project_id is not None or system_of(state, group_id) is SystemGroup.ADMINISTRATORS:
            raise invalid_value(
                field="group_id",
                rule="includable",
                message="A project includes the installation's groups, not its Administrators.",
            )
        check_grants_fit(frozenset(overrides), project_id=project_id, system=None)
        existing = state.inclusions.get((project_id, group_id))
        if existing is not None:
            require_rank(state, principal, group_id, project_id=project_id)
        before_here = (
            granted_here(state.own_grants(group_id), existing.overrides)
            if existing is not None
            else frozenset()
        )
        inclusion = GroupInclusion(
            project_id=project_id,
            group_id=group_id,
            overrides=dict(overrides),
            included_by=principal.user_id,
            included_at=self._clock.now(),
        )
        after = state.with_inclusion(inclusion)
        check_reason(granted_here(state.own_grants(group_id), overrides) - before_here, reason)
        require_givable(state, after, await self._guard.people_of(state, group_id), principal)
        if existing is None:
            if not await self._storage.group_inclusions.insert(inclusion):
                raise already_exists(ResourceKindName.GROUP, "The project includes this group.")
            await self._guard.append_to_order(state, project_id, group_id)
            change = PermissionChange.GROUP_INCLUDED
        else:
            await self._storage.group_inclusions.set_overrides(project_id, group_id, overrides)
            change = PermissionChange.GROUP_OVERRIDES_CHANGED
        await self._history.group_recorded(
            project_id,
            change,
            group_record(group, overrides=overrides, reason=reason),
            actor=principal.user_id,
        )
        await self._guard.access_changed(
            state, group_id, actor=principal.user_id, in_project=project_id
        )

    async def exclude(self, principal: Principal, project_id: ProjectId, group_id: GroupId) -> None:
        """Stop including an installation group in the project."""
        await self._access.require(principal, Action.MANAGE_MEMBERS, ProjectResource(project_id))
        state = await self._reader.whole()
        group = existing_group(state, group_id)
        if (project_id, group_id) not in state.inclusions:
            raise not_found(ResourceKindName.GROUP, "The project doesn't include this group.")
        require_rank(state, principal, group_id, project_id=project_id)
        await self._storage.group_inclusions.delete(project_id, group_id)
        await self._history.group_recorded(
            project_id,
            PermissionChange.GROUP_EXCLUDED,
            group_record(group),
            actor=principal.user_id,
        )
        await self._guard.access_changed(
            state, group_id, actor=principal.user_id, in_project=project_id
        )
