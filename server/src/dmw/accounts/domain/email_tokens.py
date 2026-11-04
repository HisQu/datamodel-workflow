"""One-time tokens sent by email: verifying an address and resetting a password.

Only the SHA-256 of a token is stored (invariant 1). A token is used at most once, until
its expiry. A user's pending tokens of one purpose all work until one of them is used,
which supersedes the others (Johannes, 4 Nov: asking twice must not void the first mail).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.credentials import TokenPurpose
from dmw.accounts.domain.users import INITIAL_CREDENTIAL_GENERATION
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import EmailTokenId
    from dmw.kernel.ids import UserId


class EmailTokenPurpose(StrEnum):
    VERIFY_EMAIL = "verify_email"
    RESET_PASSWORD = "reset_password"  # noqa: S105 - a purpose name, not a password

    @property
    def token_purpose(self) -> TokenPurpose:
        """The token prefix of this purpose."""
        return _TOKEN_PURPOSES[self]


_TOKEN_PURPOSES: Final = {
    EmailTokenPurpose.VERIFY_EMAIL: TokenPurpose.EMAIL_VERIFICATION,
    EmailTokenPurpose.RESET_PASSWORD: TokenPurpose.PASSWORD_RESET,
}


class EmailTokenState(StrEnum):
    PENDING = "pending"
    USED = "used"
    SUPERSEDED = "superseded"
    """A newer token of the same user and purpose was issued."""
    EXPIRED = "expired"
    """Never stored: observed when a pending token reaches its expiry."""


class EmailTokenEvent(StrEnum):
    USE = "use"
    SUPERSEDE = "supersede"
    EXPIRE = "expire"


EMAIL_TOKEN_STATE_MACHINE: Final = StateMachine[EmailTokenState, EmailTokenEvent](
    name="email_token",
    transitions=[
        Transition(EmailTokenState.PENDING, EmailTokenEvent.USE, EmailTokenState.USED),
        Transition(EmailTokenState.PENDING, EmailTokenEvent.SUPERSEDE, EmailTokenState.SUPERSEDED),
        Transition(EmailTokenState.PENDING, EmailTokenEvent.EXPIRE, EmailTokenState.EXPIRED),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class EmailToken:
    id: EmailTokenId
    user_id: UserId
    purpose: EmailTokenPurpose
    stored_state: EmailTokenState
    issued_at: datetime
    expires_at: datetime
    finished_at: datetime | None
    credential_generation: int = INITIAL_CREDENTIAL_GENERATION
    """The account's credential generation when the token was issued; tokens stored
    before generations existed read as issued at the initial one."""

    def observed_state(self, now: datetime) -> EmailTokenState:
        """The state at `now`: a pending token past its expiry is expired."""
        if self.stored_state is EmailTokenState.PENDING and now >= self.expires_at:
            return EMAIL_TOKEN_STATE_MACHINE.apply(EmailTokenState.PENDING, EmailTokenEvent.EXPIRE)
        return self.stored_state
