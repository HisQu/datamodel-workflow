"""Sessions: a logged-in user on one transport, until logout, revocation or expiry."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import SessionId
    from dmw.kernel.ids import UserId


class SessionTransport(StrEnum):
    """How the token travels. A session works only on the transport it was started for."""

    COOKIE = "cookie"
    """Browser: an HttpOnly cookie, plus a CSRF header on unsafe methods."""
    BEARER = "bearer"
    """API clients: `Authorization: Bearer <token>`."""


class AuthenticationMethod(StrEnum):
    """How the user proved who they are. OIDC joins after the MVP (FR-ACCESS-2)."""

    PASSWORD = "password"  # noqa: S105 - a method name, not a password
    INSTALLATION = "installation"
    """The installation's own account, in the server's process (ADR-0037 D1)."""


@dataclass(frozen=True, slots=True)
class Authentication:
    """The result of an identity provider: who, and how they proved it. Sessions start
    from this and never from credentials, so new providers do not change sessions."""

    user_id: UserId
    method: AuthenticationMethod
    credential_generation: int
    """The account's credential generation when the provider proved the user. A session
    starts only while the account is still at it, so a reset meanwhile refuses the login."""


class SessionState(StrEnum):
    ACTIVE = "active"
    ENDED = "ended"
    REVOKED = "revoked"
    EXPIRED = "expired"
    """Never stored: observed when an active session reaches its expiry."""


class SessionEvent(StrEnum):
    LOG_OUT = "log_out"
    REVOKE = "revoke"
    EXPIRE = "expire"


SESSION_STATE_MACHINE: Final = StateMachine[SessionState, SessionEvent](
    name="session",
    transitions=[
        Transition(SessionState.ACTIVE, SessionEvent.LOG_OUT, SessionState.ENDED),
        Transition(SessionState.ACTIVE, SessionEvent.REVOKE, SessionState.REVOKED),
        Transition(SessionState.ACTIVE, SessionEvent.EXPIRE, SessionState.EXPIRED),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Session:
    id: SessionId
    user_id: UserId
    transport: SessionTransport
    authentication_method: AuthenticationMethod
    stored_state: SessionState
    started_at: datetime
    expires_at: datetime
    finished_at: datetime | None

    def observed_state(self, now: datetime) -> SessionState:
        """The state at `now`: an active session past its expiry is expired."""
        if self.stored_state is SessionState.ACTIVE and now >= self.expires_at:
            return SESSION_STATE_MACHINE.apply(SessionState.ACTIVE, SessionEvent.EXPIRE)
        return self.stored_state
