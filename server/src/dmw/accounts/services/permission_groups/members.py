"""`GroupMemberService`: put people into groups and take them out (permissions revision 3,
GS-3 and GS-4; accepted by Johannes on 1 Nov 2026).

The installation's Administrators are the accounts whose role is administrator: putting
someone in or out changes their role. Everyone is every account and has no members to change.
Taking someone out needs their highest group in the list below the actor's; the installation
keeps an active administrator, each project an active member in its Administrators.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, final

from dmw.accounts.domain.group_management import (
    may_manage_person,
)
from dmw.accounts.domain.groups import GroupMember
from dmw.accounts.domain.member_suggestions import (
    MAXIMUM_SUGGESTIONS,
    AccountSuggestion,
    SuggestionQuery,
    email_hint,
)
from dmw.accounts.domain.permission_history import PermissionChange
from dmw.accounts.domain.permission_sets import (
    SystemGroup,
)
from dmw.accounts.domain.users import AccountKind, AccountRole
from dmw.accounts.domain.values import invalid_value
from dmw.accounts.services.permission_groups.guard import (
    GroupGuard,
    already_member,
    existing_group,
    group_record,
    is_administrator,
    outranked,
    require_givable,
    require_rank,
    system_of,
)
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    existing_user,
    not_found,
)

if TYPE_CHECKING:
    from dmw.accounts.domain.groups import Group
    from dmw.accounts.domain.identifiers import GroupId, JoinLinkId
    from dmw.accounts.domain.permission_state import PermissionState
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.access_control import AccessControl
    from dmw.accounts.services.permission_history import PermissionHistoryService
    from dmw.accounts.services.permission_reader import PermissionReader
    from dmw.accounts.services.request_throttle import ClientAddress, RequestThrottle
    from dmw.kernel.events import EventBus
    from dmw.kernel.ids import UserId


_UNCHANGEABLE_SETS = frozenset({SystemGroup.ADMINISTRATORS})
_WITHOUT_MEMBERS = frozenset({SystemGroup.EVERYONE})


@dataclass(frozen=True, slots=True, kw_only=True)
class MemberAddition:
    """A checked addition of one person to one group, not written yet (`check_addition`)."""

    state: PermissionState
    group: Group
    system: SystemGroup | None
    user_id: UserId
    actor: UserId


@final
class GroupMemberService:
    __slots__ = (
        "_access",
        "_clock",
        "_guard",
        "_history",
        "_reader",
        "_storage",
        "_suggestion_throttle",
    )

    def __init__(  # noqa: PLR0913 - the module's services, by keyword
        self,
        *,
        storage: AccountRecords,
        reader: PermissionReader,
        access: AccessControl,
        clock: Clock,
        history: PermissionHistoryService,
        events: EventBus,
        suggestion_throttle: RequestThrottle,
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
        self._suggestion_throttle = suggestion_throttle

    async def suggest(
        self, principal: Principal, group_id: GroupId, typed: str, address: ClientAddress
    ) -> list[AccountSuggestion]:
        """Active accounts that match what was typed and aren't in the group yet, for putting
        into it (F15): only for someone who may manage the group, so the installation's other
        accounts stay hidden from everyone else. Nothing for a query shorter than a few
        characters; `RATE_LIMITED` past the limit."""
        state = await self._reader.whole()
        group = existing_group(state, group_id)
        await self._guard.require_scope(principal, group.project_id)
        require_rank(state, principal, group_id, project_id=group.project_id)
        if system_of(state, group_id) in _WITHOUT_MEMBERS:
            raise invalid_value(
                field="group_id", rule="everyone", message="Everyone is every account already."
            )
        query = SuggestionQuery.parse(typed)
        if query is None:
            return []
        self._suggestion_throttle.admit(principal.user_id, address)
        users = await self._storage.users.find_suggestions(
            query, excluding=state.members.get(group_id, frozenset()), limit=MAXIMUM_SUGGESTIONS
        )
        return [
            AccountSuggestion(
                user_id=user.id, display_name=user.display_name, email_hint=email_hint(user.email)
            )
            for user in users
        ]

    # ------------------------------------------------------------ the members

    async def add_member(self, principal: Principal, group_id: GroupId, user_id: UserId) -> None:
        """Put a person into a group: someone who manages it may, if the group gives nothing
        they may not give (GS-4)."""
        addition = await self.check_addition(principal, group_id, user_id)
        if not await self.write_addition(addition):
            raise already_member()
        await self.record_addition(addition)

    async def check_addition(
        self, principal: Principal, group_id: GroupId, user_id: UserId
    ) -> MemberAddition:
        """Every check of putting the person into the group by `principal`, nothing written:
        scope, rank, an active account not in the group yet, and nothing ungivable (GS-4)."""
        state = await self._reader.whole()
        group = existing_group(state, group_id)
        system = system_of(state, group_id)
        await self._guard.require_scope(principal, group.project_id)
        require_rank(state, principal, group_id, project_id=group.project_id)
        if system in _WITHOUT_MEMBERS:
            raise invalid_value(
                field="group_id", rule="everyone", message="Everyone is every account already."
            )
        user = (
            await existing_user(self._storage.users, user_id)
            if group.project_id is None
            else await self._storage.users.find_joinable(user_id)
        )
        if user is None and user_id == principal.user_id:
            # Only the installation is in no list of joinable accounts and acts itself: it
            # puts itself into its own project's groups, as loading the DMW library does.
            user = await self._storage.users.find_installation()
            user = user if user is not None and user.id == user_id else None
        if user is None:
            raise not_found(
                ResourceKindName.ACCOUNT, "No active account has this ID. Invite them instead."
            )
        if user_id in state.members.get(group_id, frozenset()):
            raise already_member()
        require_givable(
            state, state.with_member(group_id, user_id), (user_id,), principal, joining=True
        )
        return MemberAddition(
            state=state, group=group, system=system, user_id=user_id, actor=principal.user_id
        )

    async def write_addition(self, addition: MemberAddition) -> bool:
        """Write a checked addition: true once written; false if definitely not, because the
        person was put in meanwhile. If it raises, whether it was written is unknown."""
        group, user_id = addition.group, addition.user_id
        if addition.system is SystemGroup.ADMINISTRATORS:
            changed = await self._storage.users.change_account_role(
                user_id, expected=AccountRole.MEMBER, target=AccountRole.ADMINISTRATOR
            )
            return changed is not None
        return await self._storage.group_members.insert(
            GroupMember(
                group_id=group.id,
                user_id=user_id,
                added_by=addition.actor,
                added_at=self._clock.now(),
            )
        )

    async def record_addition(
        self, addition: MemberAddition, *, join_link: JoinLinkId | None = None
    ) -> None:
        """Record a written addition; `join_link`: the link it came through."""
        group, user_id, actor = addition.group, addition.user_id, addition.actor
        await self._history.group_recorded(
            group.project_id,
            PermissionChange.GROUP_MEMBER_ADDED,
            replace(group_record(group), join_link_id=join_link),
            actor=actor,
            user_id=user_id,
        )
        await self._guard.access_changed(
            addition.state, group.id, actor=actor, people=frozenset({user_id})
        )

    async def remove_member(self, principal: Principal, group_id: GroupId, user_id: UserId) -> None:
        """Take a person out of a group. Their highest group in the list must be below the
        actor's; the installation keeps an active administrator, each project an active
        member in its Administrators, and the installation's account its place."""
        state = await self._reader.whole()
        group = existing_group(state, group_id)
        system = system_of(state, group_id)
        await self._guard.require_scope(principal, group.project_id)
        require_rank(state, principal, group_id, project_id=group.project_id)
        if not may_manage_person(
            state,
            user_id,
            project_id=group.project_id,
            actor=principal.user_id,
            administrator=is_administrator(principal),
        ):
            raise outranked()
        if user_id not in state.members.get(group_id, frozenset()):
            raise not_found(ResourceKindName.GROUP_MEMBER, "This person is not in the group.")
        user = await existing_user(self._storage.users, user_id)
        await self._guard.keep_member(
            state, group_id, user_id, installation_account=user.kind is AccountKind.INSTALLATION
        )
        if system is SystemGroup.ADMINISTRATORS:
            changed = await self._storage.users.change_account_role(
                user_id, expected=AccountRole.ADMINISTRATOR, target=AccountRole.MEMBER
            )
            if changed is None:
                raise not_found(ResourceKindName.GROUP_MEMBER, "This person is not in the group.")
        elif not await self._storage.group_members.delete(group_id, user_id):
            raise not_found(ResourceKindName.GROUP_MEMBER, "This person is not in the group.")
        await self._history.group_recorded(
            group.project_id,
            PermissionChange.GROUP_MEMBER_REMOVED,
            group_record(group),
            actor=principal.user_id,
            user_id=user_id,
        )
        await self._guard.access_changed(
            state, group_id, actor=principal.user_id, people=frozenset({user_id})
        )
