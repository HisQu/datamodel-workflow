"""Administrators list, disable and enable accounts. Disabling ends every session."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permissions import Action, InstallationResource
from dmw.accounts.domain.users import ACCOUNT_STATE_MACHINE, AccountEvent
from dmw.accounts.service.failures import existing_user, lost_transition_error
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.users import User
    from dmw.accounts.persistence.users import UserRepository
    from dmw.accounts.service.access_control import AccessControl
    from dmw.accounts.service.sessions import SessionService
    from dmw.kernel.ids import UserId


@final
class UserAdministrationService:
    __slots__ = ("_access", "_sessions", "_users")

    def __init__(
        self, *, users: UserRepository, sessions: SessionService, access: AccessControl
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._access = access

    async def display_names(self, user_ids: Iterable[UserId]) -> dict[UserId, str]:
        """Display names of existing users, for showing who wrote what in a Thread. The
        caller has checked that the asking user may read the context they appear in."""
        found = await self._users.find_by_ids(user_ids)
        return {user_id: user.display_name.text for user_id, user in found.items()}

    async def list_users(self, principal: Principal) -> list[User]:
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        return await self._users.list_all()

    async def disable(self, principal: Principal, user_id: UserId) -> User:
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        if user_id == principal.user_id:
            # Keeps the last administrator from locking everyone out.
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "You may not disable your own account.",
                details={"action": Action.MANAGE_ACCOUNTS.value, "reason": "own_account"},
            )
        disabled = await self._apply(user_id, AccountEvent.DISABLE)
        await self._sessions.revoke_all_of(user_id)
        return disabled

    async def enable(self, principal: Principal, user_id: UserId) -> User:
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())
        return await self._apply(user_id, AccountEvent.ENABLE)

    async def _apply(self, user_id: UserId, event: AccountEvent) -> User:
        user = await existing_user(self._users, user_id)
        target = ACCOUNT_STATE_MACHINE.apply(user.state, event)
        changed = await self._users.change_state(user_id, expected=user.state, target=target)
        if changed is not None:
            return changed
        current = await existing_user(self._users, user_id)
        raise lost_transition_error(ACCOUNT_STATE_MACHINE, current.state, event)
