"""Password reset by emailed link, as in v1 (Q-36): one use, for the configured minutes.

Asking never reveals whether an email has an account. Choosing the new password ends every
session of the account, and, since the link proves the email, verifies it too.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.email_tokens import EmailTokenPurpose
from dmw.accounts.domain.users import AccountState
from dmw.accounts.email.messages import EmailTemplate
from dmw.accounts.services.registration import account_email
from dmw.accounts.services.shared_lookups import existing_user

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import Password, PasswordPolicy, SecretToken
    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.email.outbox import EmailOutbox
    from dmw.accounts.persistence.users import UserRepository
    from dmw.accounts.ports import PasswordHasher
    from dmw.accounts.services.connector_pairing import ConnectorPairingService
    from dmw.accounts.services.email_links import EmailTokenIssuer
    from dmw.accounts.services.registration import RegistrationService
    from dmw.accounts.services.request_throttle import ClientAddress, RequestThrottle
    from dmw.accounts.services.sessions import SessionService

RESETTABLE_STATES: Final = frozenset(
    {AccountState.ACTIVE, AccountState.PENDING_VERIFICATION, AccountState.PENDING_APPROVAL}
)
"""Disabled and rejected accounts get no link: a new password would not let them in."""


@final
class PasswordResetService:
    __slots__ = (
        "_connectors",
        "_hasher",
        "_issuer",
        "_outbox",
        "_policy",
        "_registration",
        "_sessions",
        "_throttle",
        "_users",
    )

    def __init__(  # noqa: PLR0913 - collaborators are injected by keyword
        self,
        *,
        users: UserRepository,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        issuer: EmailTokenIssuer,
        outbox: EmailOutbox,
        throttle: RequestThrottle,
        sessions: SessionService,
        registration: RegistrationService,
        connectors: ConnectorPairingService,
    ) -> None:
        self._connectors = connectors
        self._users = users
        self._hasher = hasher
        self._policy = policy
        self._issuer = issuer
        self._outbox = outbox
        self._throttle = throttle
        self._sessions = sessions
        self._registration = registration

    async def request(self, email: EmailAddress, address: ClientAddress) -> None:
        """Mail a reset link if the email has an account that may sign in after it."""
        self._throttle.admit(email, address)
        user = await self._users.find_by_email(email)
        if user is None or user.state not in RESETTABLE_STATES:
            return
        link = await self._issuer.issue_link(user.id, EmailTokenPurpose.RESET_PASSWORD)
        self._outbox.submit(account_email(user, EmailTemplate.PASSWORD_RESET, link))

    async def confirm(self, token: SecretToken, new_password: Password) -> None:
        """Set the new password with a reset link, once, and end every session and
        connector: whoever took the account over loses both (security review L-2)."""
        # A password that breaks the policy must not use up the link.
        self._policy.check(new_password)
        used = await self._issuer.use(token, EmailTokenPurpose.RESET_PASSWORD)
        user = await existing_user(self._users, used.user_id)
        await self._users.set_password_hash(user.id, await self._hasher.hash(new_password))
        await self._sessions.revoke_all_of(user.id)
        await self._connectors.revoke_all_of(user.id)
        await self._registration.mark_email_verified(user)
