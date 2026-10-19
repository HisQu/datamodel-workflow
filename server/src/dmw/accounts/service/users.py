"""Administrators list, approve, reject, disable and enable accounts. Disabling ends every
session; approving a registration tells its owner by mail."""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.permissions import Action, InstallationResource
from dmw.accounts.domain.users import PENDING_ACCOUNT_STATES, AccountEvent
from dmw.accounts.email.messages import EmailTemplate
from dmw.accounts.service.email_links import SIGN_IN_PAGE
from dmw.accounts.service.failures import apply_account_event, existing_user
from dmw.accounts.service.registration import account_email
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.users import User
    from dmw.accounts.email.outbox import EmailOutbox
    from dmw.accounts.persistence.users import UserRepository
    from dmw.accounts.service.access_control import AccessControl
    from dmw.accounts.service.email_links import WebAppLinks
    from dmw.accounts.service.sessions import SessionService
    from dmw.kernel.ids import UserId


@final
class UserAdministrationService:
    __slots__ = ("_access", "_links", "_outbox", "_sessions", "_users")

    def __init__(
        self,
        *,
        users: UserRepository,
        sessions: SessionService,
        access: AccessControl,
        outbox: EmailOutbox,
        links: WebAppLinks,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._access = access
        self._outbox = outbox
        self._links = links

    async def display_names(self, user_ids: Iterable[UserId]) -> dict[UserId, str]:
        """Display names of existing users, for showing who wrote what in a Thread. The
        caller has checked that the asking user may read the context they appear in."""
        found = await self._users.find_by_ids(user_ids)
        return {user_id: user.display_name.text for user_id, user in found.items()}

    async def list_users(self, principal: Principal) -> list[User]:
        await self._require_administrator(principal)
        return await self._users.list_all()

    async def list_pending(self, principal: Principal) -> list[User]:
        """Registrations waiting for a decision, oldest first: verified ones and, for
        installations without mail, unverified ones."""
        await self._require_administrator(principal)
        return await self._users.list_in_states(PENDING_ACCOUNT_STATES)

    async def approve(self, principal: Principal, user_id: UserId) -> User:
        await self._require_administrator(principal)
        approved = await self._apply(user_id, AccountEvent.APPROVE)
        self._outbox.submit(
            account_email(approved, EmailTemplate.ACCOUNT_APPROVED, self._links.page(SIGN_IN_PAGE))
        )
        return approved

    async def reject(self, principal: Principal, user_id: UserId) -> User:
        await self._require_administrator(principal)
        return await self._apply(user_id, AccountEvent.REJECT)

    async def disable(self, principal: Principal, user_id: UserId) -> User:
        await self._require_administrator(principal)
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
        await self._require_administrator(principal)
        return await self._apply(user_id, AccountEvent.ENABLE)

    async def _require_administrator(self, principal: Principal) -> None:
        await self._access.require(principal, Action.MANAGE_ACCOUNTS, InstallationResource())

    async def _apply(self, user_id: UserId, event: AccountEvent) -> User:
        user = await existing_user(self._users, user_id)
        return await apply_account_event(self._users, user, event)
