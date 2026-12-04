"""`GroupGuard`: the checks every change of groups as permission sets passes (permissions
revision 3, GS-3 and GS-4; accepted by Johannes on 1 Nov 2026): the scope's manage permission,
the rank in its list, the one grant check over what anyone would newly hold, the invariants,
and the order's bookkeeping. One place, so no change forgets one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.group_management import (
    KEPT_ACTIVE_GROUPS,
    KeptMember,
    active_person,
    held_everywhere,
    kept_member,
    may_manage_group,
    scope_list,
    ungivable,
)
from dmw.accounts.domain.permission_history import GroupChangeRecord
from dmw.accounts.domain.permission_sets import (
    Grant,
    Permission,
    SystemGroup,
)
from dmw.accounts.domain.permission_state import (
    GroupOrder,
    PermissionState,
)
from dmw.accounts.domain.permissions import Action, InstallationResource, ProjectResource
from dmw.accounts.domain.users import AccountRole, AccountState
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    already_exists,
    not_found,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.events import ProjectAccessChanged

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId
    from dmw.accounts.domain.permission_sets import GrantSet, Override
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import ProjectId, UserId


@final
class GroupGuard:
    __slots__ = ("_access", "_clock", "_events", "_history", "_reader", "_storage")

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        reader: PermissionReader,
        access: AccessControl,
        clock: Clock,
        events: EventBus,
        history: PermissionHistoryService,
    ) -> None:
        self._history = history
        self._events = events
        self._storage = storage
        self._reader = reader
        self._access = access
        self._clock = clock

    async def access_changed(
        self,
        state: PermissionState,
        group_id: GroupId,
        *,
        actor: UserId,
        in_project: ProjectId | None = None,
        people: frozenset[UserId] | None = None,
    ) -> None:
        """After a write through the group, `state` being the one before it. Whoever may no
        longer view a project stops curating its items there, so a curation doesn't come back
        when they return, as leaving a project ended it (FR-ACCESS-3). Then tell other
        modules whose access may have changed, and where (SOT-01c): `people` given, or
        everyone the group reaches; `in_project`, or the group's own project, or every
        project for an installation group."""
        affected = people if people is not None else await self.people_of(state, group_id)
        await self._end_item_curations_lost(state, affected, actor=actor)
        if people is None and system_of(state, group_id) is not SystemGroup.EVERYONE:
            people = state.people_in(group_id)
        group = state.groups.get(group_id)
        project = in_project if in_project is not None else (group.project_id if group else None)
        await self._events.publish(
            ProjectAccessChanged(
                user_ids=people,
                project_ids=frozenset({project}) if project is not None else None,
                at=self._clock.now(),
            )
        )

    async def _end_item_curations_lost(
        self, before: PermissionState, people: Iterable[UserId], *, actor: UserId
    ) -> None:
        after = await self._reader.whole()
        view = Grant(Permission.VIEW)
        for user_id in people:
            lost = {
                scoped.project_id
                for scoped in held_everywhere(before, user_id) - held_everywhere(after, user_id)
                if scoped.grant == view and scoped.project_id is not None
            }
            for project_id in lost:
                for assignment in await self._storage.curator_assignments.list_for(
                    project_id, user_id=user_id
                ):
                    if assignment.scope.item_id is not None and (
                        await self._storage.curator_assignments.delete(project_id, assignment.id)
                    ):
                        await self._history.curation_revoked(assignment, actor=actor)

    async def keep_on_leaving_everywhere(self, state: PermissionState, user_id: UserId) -> None:
        """Before an account stops being active: the installation keeps an active
        administrator, and each project's Administrators a direct active member (GS-3)."""
        for group_id, members in state.members.items():
            if user_id in members and system_of(state, group_id) in KEPT_ACTIVE_GROUPS:
                await self.keep_member(state, group_id, user_id)

    async def require_scope(self, principal: Principal, project_id: ProjectId | None) -> None:
        if project_id is None:
            await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        else:
            await self._access.require(
                principal, Action.MANAGE_MEMBERS, ProjectResource(project_id)
            )

    async def people_of(self, state: PermissionState, group_id: GroupId) -> frozenset[UserId]:
        """Everyone the group reaches; for Everyone, every active account."""
        if system_of(state, group_id) is SystemGroup.EVERYONE:
            return frozenset(
                user.id for user in await self._storage.users.list_in_states((AccountState.ACTIVE,))
            )
        return state.people_in(group_id)

    async def keep_member(
        self,
        state: PermissionState,
        group_id: GroupId,
        leaving: UserId,
        *,
        installation_account: bool = False,
    ) -> None:
        """Refuse taking someone out of a group that keeps them whoever asks (`kept_member`)."""
        active: frozenset[UserId] = frozenset()
        if system_of(state, group_id) in KEPT_ACTIVE_GROUPS:
            others = state.members.get(group_id, frozenset()) - {leaving}
            users = await self._storage.users.find_by_ids(others)
            active = frozenset(user.id for user in users.values() if active_person(user))
        installation = leaving if installation_account else None
        kept = kept_member(state, group_id, leaving, active=active, installation=installation)
        if kept is KeptMember.INSTALLATION_ACCOUNT:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "The installation's own account keeps its place.",
                details={"action": Action.MANAGE_MEMBERS.value, "reason": "installation"},
            )
        if kept is not None:
            raise DmwError(
                ErrorCode.LAST_ADMINISTRATOR
                if kept is KeptMember.LAST_ADMINISTRATOR
                else ErrorCode.LAST_PROJECT_ADMINISTRATOR,
                "This group needs another active member first.",
                details={"group_id": str(group_id)},
            )

    async def append_to_order(
        self, state: PermissionState, project_id: ProjectId | None, group_id: GroupId
    ) -> None:
        """A new entry joins the bottom of its list, above Everyone; `scope_list` puts a
        child right below its parent."""
        current = scope_list(state, project_id)
        everyone = [g for g in current if system_of(state, g) is SystemGroup.EVERYONE]
        rest = [g for g in current if g not in everyone]
        stored = state.orders.get(project_id)
        revision = stored.revision if stored is not None else 0
        await self.store_order(project_id, (*rest, group_id, *everyone), revision + 1)

    async def store_order(
        self, project_id: ProjectId | None, group_ids: tuple[GroupId, ...], revision: int
    ) -> bool:
        order = GroupOrder(project_id=project_id, group_ids=group_ids, revision=revision)
        if revision == 1:
            return await self._storage.group_orders.insert(order)
        return await self._storage.group_orders.replace(order)


def require_rank(
    state: PermissionState,
    principal: Principal,
    group_id: GroupId,
    *,
    project_id: ProjectId | None,
) -> None:
    if not may_manage_group(
        state,
        group_id,
        project_id=project_id,
        actor=principal.user_id,
        administrator=is_administrator(principal),
    ):
        raise outranked()


def require_givable(
    before: PermissionState,
    after: PermissionState,
    people: Iterable[UserId],
    principal: Principal,
    *,
    joining: bool = False,
) -> None:
    """Refuse a change that gives someone a permission the actor may not give (GS-4);
    `joining`: it only puts people into groups."""
    missing = ungivable(
        before,
        after,
        people,
        actor=principal.user_id,
        administrator=is_administrator(principal),
        joining=joining,
    )
    if missing:
        raise DmwError(
            ErrorCode.PERMISSION_DENIED,
            "This would give permissions you may not give.",
            details={
                "action": Action.MANAGE_MEMBERS.value,
                "reason": "grant_authority",
                "permissions": ", ".join(sorted({str(scoped.grant) for scoped in missing})),
            },
        )


def is_administrator(principal: Principal) -> bool:
    return principal.account_role is AccountRole.ADMINISTRATOR


def existing_group(state: PermissionState, group_id: GroupId) -> Group:
    group = state.groups.get(group_id)
    if group is None:
        raise group_not_found()
    return group


def system_of(state: PermissionState, group_id: GroupId) -> SystemGroup | None:
    record = state.permissions.get(group_id)
    return record.system if record is not None else None


def group_record(
    group: Group,
    *,
    grants: GrantSet | None = None,
    overrides: Mapping[Grant, Override] | None = None,
    reason: str | None = None,
) -> GroupChangeRecord:
    return GroupChangeRecord(
        group_id=group.id,
        group_name=group.name.text,
        parent_id=group.parent_id,
        grants=grants,
        overrides=dict(overrides) if overrides is not None else None,
        reason=reason,
    )


def group_not_found() -> DmwError:
    return not_found(ResourceKindName.GROUP, "No group has this ID.")


def name_taken() -> DmwError:
    return already_exists(ResourceKindName.GROUP, "A group of this name exists already here.")


def already_member() -> DmwError:
    return already_exists(ResourceKindName.GROUP_MEMBER, "This person is in the group already.")


def outranked() -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "Only groups and people below your highest group can be managed.",
        details={"action": Action.MANAGE_MEMBERS.value, "reason": "rank"},
    )


def reordered_meanwhile() -> DmwError:
    return DmwError(
        ErrorCode.GROUP_ORDER_CONFLICT, "Someone changed this order meanwhile. Reload it."
    )
