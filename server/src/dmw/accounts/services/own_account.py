"""`OwnAccountService`: what a signed-in person changes in their own account (F82, #338).

The name: every screen reads it from the account, so it shows at once, and records that keep
a name keep the one they were made under.

The password (PRV-174): only with the current one, checked and counted as a login is. The
new one ends every other session and revokes every connector of the account, as a reset
does (security review L-2), and keeps the session that changed it. The write comes first,
then the two revocations, in the reset's order: if they fail, the new password stands, and
changing it again with it ends them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.services.sessions import PasswordCredentials
from dmw.accounts.services.shared_lookups import existing_user
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import Password, PasswordPolicy
    from dmw.accounts.domain.permissions import Principal
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import DisplayName
    from dmw.accounts.persistence.ports.identity import OwnAccountRecords, UserRecords
    from dmw.accounts.ports import PasswordHasher
    from dmw.accounts.services.connector_pairing import ConnectorPairingService
    from dmw.accounts.services.request_throttle import ClientAddress
    from dmw.accounts.services.sessions import AuthenticatedSession, SessionService


@final
class OwnAccountService:
    __slots__ = ("_connectors", "_hasher", "_own_accounts", "_policy", "_sessions", "_users")

    def __init__(  # noqa: PLR0913 - collaborators are injected by keyword
        self,
        *,
        users: UserRecords,
        own_accounts: OwnAccountRecords,
        sessions: SessionService,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        connectors: ConnectorPairingService,
    ) -> None:
        self._users = users
        self._own_accounts = own_accounts
        self._sessions = sessions
        self._hasher = hasher
        self._policy = policy
        self._connectors = connectors

    async def change_display_name(self, principal: Principal, name: DisplayName) -> User:
        """Rename the principal's own account; the account as it is now."""
        await self._own_accounts.change_display_name(principal.user_id, name)
        # An account gone meanwhile: `existing_user` says so.
        return await existing_user(self._users, principal.user_id)

    async def change_password(
        self,
        signed_in: AuthenticatedSession,
        current: Password,
        new: Password,
        *,
        client_address: ClientAddress,
    ) -> None:
        """`INVALID_VALUE` for a new password the policy refuses, before anything is checked;
        `INVALID_CREDENTIALS` for a wrong current one, counted as a failed login, and
        `RATE_LIMITED` while logins back off."""
        self._policy.check(new)
        user = signed_in.user
        checked = await self._sessions.confirm_password(
            PasswordCredentials(email=user.email, password=current), client_address=client_address
        )
        changed = checked.user_id == user.id and await self._own_accounts.change_password(
            user.id,
            generation=checked.credential_generation,
            password_hash=await self._hasher.hash(new),
        )
        if not changed:
            # A reset or another change since the check: the password checked is no longer
            # the account's.
            raise DmwError(ErrorCode.INVALID_CREDENTIALS, "The current password is wrong.")
        await self._sessions.revoke_others_of(user.id, keep=signed_in.session.id)
        await self._connectors.revoke_all_of(user.id)
