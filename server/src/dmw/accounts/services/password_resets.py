"""Password reset by emailed link, as in v1 (Q-36): one use, for the configured minutes.

Asking never reveals whether an email has an account. Choosing the new password ends every
session of the account, and, since the link proves the email, verifies it too.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.accounts.domain.email_tokens import EmailTokenPurpose
from dmw.accounts.domain.users import RESETTABLE_STATES

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import Password, PasswordPolicy, SecretToken
    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.persistence.ports.identity import UserRecords
    from dmw.accounts.ports import PasswordHasher
    from dmw.accounts.services.credential_ends import CredentialEnds
    from dmw.accounts.services.email_links import EmailTokenIssuer
    from dmw.accounts.services.registration import RegistrationService
    from dmw.accounts.services.request_throttle import ClientAddress, RequestThrottle


@final
class PasswordResetService:
    __slots__ = (
        "_ends",
        "_hasher",
        "_issuer",
        "_policy",
        "_registration",
        "_throttle",
        "_users",
    )

    def __init__(  # noqa: PLR0913 - collaborators are injected by keyword
        self,
        *,
        users: UserRecords,
        hasher: PasswordHasher,
        policy: PasswordPolicy,
        issuer: EmailTokenIssuer,
        throttle: RequestThrottle,
        registration: RegistrationService,
        ends: CredentialEnds,
    ) -> None:
        self._ends = ends
        self._users = users
        self._hasher = hasher
        self._policy = policy
        self._issuer = issuer
        self._throttle = throttle
        self._registration = registration

    async def request(self, email: EmailAddress, address: ClientAddress) -> None:
        """Mail a reset link if the email has an account that may sign in after it."""
        self._throttle.admit(email, address)
        user = await self._users.find_by_email(email)
        if user is None or user.state not in RESETTABLE_STATES:
            return
        await self._registration.send_password_reset(user)

    async def confirm(self, token: SecretToken, new_password: Password) -> None:
        """Set the new password with a reset link, once, and end everything the old
        credential gave out: whoever took the account over loses it (L-2, PRV-179)."""
        # A password that breaks the policy must not use up the link.
        self._policy.check(new_password)
        link = await self._issuer.check(token, EmailTokenPurpose.RESET_PASSWORD)
        # The password, the email proof and the next credential generation are one write at
        # the link's generation, so a claim or another reset since voids the link.
        await self._registration.prove_email(
            link.user_id,
            generation=link.credential_generation,
            password_hash=await self._hasher.hash(new_password),
        )
        await self._ends.credentials_replaced(link.user_id, keep=None)
        await self._issuer.finish(link)
