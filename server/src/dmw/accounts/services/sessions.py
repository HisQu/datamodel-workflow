"""Login with a password, sessions, and turning a presented token into a principal."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.credentials import Password, SecretToken, TokenPurpose
from dmw.accounts.domain.identifiers import SessionId
from dmw.accounts.domain.permissions import Principal
from dmw.accounts.domain.sessions import (
    SESSION_STATE_MACHINE,
    Authentication,
    AuthenticationMethod,
    Session,
    SessionEvent,
    SessionState,
)
from dmw.accounts.domain.users import PENDING_ACCOUNT_STATES, AccountState, AccountWait
from dmw.accounts.services.shared_lookups import (
    ResourceKindName,
    lost_transition_error,
    not_found,
)
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime, timedelta

    from dmw.accounts.domain.credentials import PasswordHash
    from dmw.accounts.domain.sessions import SessionTransport
    from dmw.accounts.domain.users import User
    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.persistence.ports.identity import SessionRecords, UserRecords
    from dmw.accounts.ports import Clock, IdentityProvider, PasswordHasher
    from dmw.accounts.services.login_throttle import LoginThrottle
    from dmw.accounts.services.onboarding import AccountOnboarding
    from dmw.accounts.services.request_throttle import ClientAddress
    from dmw.kernel.ids import UserId


@dataclass(frozen=True, slots=True)
class PasswordCredentials:
    email: EmailAddress
    password: Password


@dataclass(frozen=True, slots=True, kw_only=True)
class StartedSession:
    """A new session and its token. The token is shown once and never stored."""

    session: Session
    user: User
    token: SecretToken

    @property
    def principal(self) -> Principal:
        return Principal(user_id=self.user.id, account_role=self.user.account_role)


@dataclass(frozen=True, slots=True, kw_only=True)
class AuthenticatedSession:
    """The session a request presented, with its active user."""

    session: Session
    user: User

    @property
    def principal(self) -> Principal:
        return Principal(user_id=self.user.id, account_role=self.user.account_role)


class SessionLapse(StrEnum):
    """Why a session no longer counts."""

    SESSION_ENDED = "session_ended"
    ACCOUNT_INACTIVE = "account_inactive"


def _opened_by(user: User, method: AuthenticationMethod) -> bool:
    """Whether `method` can open a session of the account: a credential's only where the
    account may hold one."""
    return user.may_hold_credential or method is AuthenticationMethod.INSTALLATION


def standing(session: Session | None, user: User | None, now: datetime) -> User | SessionLapse:
    """The session's user while the session counts: it is active and so is its account. The
    one test behind a request's session and every re-check after a grant made in one."""
    if session is None or session.observed_state(now) is not SessionState.ACTIVE:
        return SessionLapse.SESSION_ENDED
    if user is None or user.state is not AccountState.ACTIVE:
        return SessionLapse.ACCOUNT_INACTIVE
    if not _opened_by(user, session.authentication_method):
        return SessionLapse.SESSION_ENDED
    return user


async def session_standing(
    sessions: SessionRecords, users: UserRecords, session_id: SessionId, *, now: datetime
) -> User | SessionLapse:
    """`standing` of a session read now. A grant made in a session reads it again after its
    write (PRV-179): either the ends of a change, reset or disable find the grant, or this read
    finds the session ended and the grant is undone at once."""
    session = await sessions.find_by_id(session_id)
    user = None if session is None else await users.find_by_id(session.user_id)
    return standing(session, user, now)


def lapsed_while_granting(lapse: SessionLapse) -> DmwError:
    """What a request answers whose grant was undone because its session ended meanwhile."""
    return DmwError(
        ErrorCode.AUTHENTICATION_REQUIRED,
        "The session ended while this was granted, so it was undone: sign in again.",
        details={"reason": lapse.value},
    )


def _invalid_credentials() -> DmwError:
    # One message for an unknown email and a wrong password, so neither is revealed.
    return DmwError(ErrorCode.INVALID_CREDENTIALS, "The email or the password is wrong.")


def _authentication_required() -> DmwError:
    # One message for a missing, unknown, expired, ended or misused token.
    return DmwError(
        ErrorCode.AUTHENTICATION_REQUIRED, "Log in first; the session is missing or has ended."
    )


def _startable(user: User | None, authentication: Authentication) -> User:
    """`user`, if a session may start for `authentication` now: the account is active and
    still at the credential generation the provider checked."""
    if user is None or user.state is not AccountState.ACTIVE:
        raise _authentication_required()
    if not _opened_by(user, authentication.method):
        raise _invalid_credentials()
    if user.credential_generation != authentication.credential_generation:
        # The checked credential was replaced since: refused as a wrong password is.
        raise _invalid_credentials()
    return user


_WAIT_MESSAGES: Final[Mapping[AccountWait, str]] = MappingProxyType(
    {
        AccountWait.CONFIRM_EMAIL: "Confirm your email address; the link is in the mail we sent.",
        AccountWait.CONFIRM_EMAIL_THEN_APPROVAL: "Confirm your email address; the link is in "
        "the mail we sent. Then an administrator approves the account.",
        AccountWait.APPROVAL: "An administrator has not approved this account yet.",
    }
)


def _pending(state: AccountState, wait: AccountWait) -> DmwError:
    """Said only to someone who knows the password: what the account waits for (F133)."""
    return DmwError(
        ErrorCode.ACCOUNT_PENDING,
        _WAIT_MESSAGES[wait],
        details={"state": state.value, "waits_for": wait.value},
    )


def _not_active(state: AccountState) -> DmwError:
    if state is AccountState.REJECTED:
        return DmwError(ErrorCode.ACCOUNT_DISABLED, "This registration was not approved.")
    return DmwError(ErrorCode.ACCOUNT_DISABLED, "This account is disabled.")


@final
class PasswordIdentityProvider:
    """`IdentityProvider[PasswordCredentials]`: DMW's own email-and-password login."""

    __slots__ = ("_decoy_hash", "_hasher", "_onboarding", "_users")

    def __init__(
        self, users: UserRecords, hasher: PasswordHasher, onboarding: AccountOnboarding
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._onboarding = onboarding
        self._decoy_hash: PasswordHash | None = None

    async def authenticate(self, credentials: PasswordCredentials) -> Authentication:
        found = await self._users.find_credentials_by_email(credentials.email)
        if found is None or not found.user.may_hold_credential:
            await self._spend_one_verification(credentials.password)
            raise _invalid_credentials()
        if not await self._hasher.verify(found.password_hash, credentials.password):
            raise _invalid_credentials()
        if found.user.state in PENDING_ACCOUNT_STATES:
            raise _pending(found.user.state, await self._onboarding.waits_for(found.user))
        if found.user.state is not AccountState.ACTIVE:
            # Said only to someone who knows the password.
            raise _not_active(found.user.state)
        if self._hasher.needs_rehash(found.password_hash):
            # The hashing parameters changed. A concurrent change of the hash wins, and the
            # generation it started refuses this login's session.
            await self._users.replace_password_hash(
                found.user.id,
                expected=found.password_hash,
                replacement=await self._hasher.hash(credentials.password),
            )
        return Authentication(
            user_id=found.user.id,
            method=AuthenticationMethod.PASSWORD,
            credential_generation=found.user.credential_generation,
        )

    async def _spend_one_verification(self, password: Password) -> None:
        """Verify against a decoy hash, so an unknown email takes as long as a known one."""
        if self._decoy_hash is None:
            self._decoy_hash = await self._hasher.hash(Password(secrets.token_urlsafe(16)))
        await self._hasher.verify(self._decoy_hash, password)


@final
class SessionService:
    __slots__ = (
        "_clock",
        "_lifetime",
        "_login_throttle",
        "_password_provider",
        "_sessions",
        "_users",
    )

    def __init__(  # noqa: PLR0913 - the service's collaborators, by keyword
        self,
        *,
        sessions: SessionRecords,
        users: UserRecords,
        password_provider: IdentityProvider[PasswordCredentials],
        login_throttle: LoginThrottle,
        clock: Clock,
        lifetime: timedelta,
    ) -> None:
        self._sessions = sessions
        self._users = users
        self._password_provider = password_provider
        self._login_throttle = login_throttle
        self._clock = clock
        self._lifetime = lifetime

    async def log_in_with_password(
        self,
        credentials: PasswordCredentials,
        transport: SessionTransport,
        *,
        client_address: ClientAddress,
    ) -> StartedSession:
        """`RATE_LIMITED` while the email or the address backs off after failed logins."""
        authentication = await self.confirm_password(credentials, client_address=client_address)
        return await self.start(authentication, transport)

    async def confirm_password(
        self, credentials: PasswordCredentials, *, client_address: ClientAddress
    ) -> Authentication:
        """The password checked as a login checks it, and counted with the logins: for a
        login, and for a signed-in person who changes a credential (#338), so guessing there
        is no faster than here."""
        self._login_throttle.admit(credentials.email, client_address)
        try:
            authentication = await self._password_provider.authenticate(credentials)
        except DmwError as error:
            if error.code is ErrorCode.INVALID_CREDENTIALS:
                self._login_throttle.record_failure(credentials.email, client_address)
            raise
        self._login_throttle.record_success(credentials.email)
        return authentication

    async def start(
        self, authentication: Authentication, transport: SessionTransport
    ) -> StartedSession:
        """Start a session for an authenticated user, whichever provider proved them, while
        the account is active at the credential generation the provider checked."""
        user = _startable(await self._users.find_by_id(authentication.user_id), authentication)
        now = self._clock.now()
        token = SecretToken.issue(TokenPurpose.SESSION)
        session = Session(
            id=SessionId.generate(),
            user_id=user.id,
            transport=transport,
            authentication_method=authentication.method,
            stored_state=SessionState.ACTIVE,
            started_at=now,
            expires_at=now + self._lifetime,
            finished_at=None,
        )
        await self._sessions.insert(session, token.digest())
        # A reset or a disable writes the account before it ends the account's sessions. Read
        # the account again after the insert: either that revocation finds this session, or
        # this read finds the change and the session ends here.
        try:
            _startable(await self._users.find_by_id(user.id), authentication)
        except DmwError:
            revoked = SESSION_STATE_MACHINE.apply(SessionState.ACTIVE, SessionEvent.REVOKE)
            await self._sessions.finish(session.id, target=revoked, now=self._clock.now())
            raise
        return StartedSession(session=session, user=user, token=token)

    async def authenticate(
        self, token: SecretToken, transport: SessionTransport
    ) -> AuthenticatedSession:
        """The active session and user for `token` on `transport`, or
        `AUTHENTICATION_REQUIRED`."""
        session = await self._sessions.find_by_token_digest(token.digest())
        if session is None or session.transport is not transport:
            raise _authentication_required()
        user = standing(session, await self._users.find_by_id(session.user_id), self._clock.now())
        if isinstance(user, SessionLapse):
            raise _authentication_required()
        return AuthenticatedSession(session=session, user=user)

    async def still_counts(self, session_id: SessionId) -> User | SessionLapse:
        """`session_standing` of a session, for a grant made in it (PRV-179)."""
        return await session_standing(
            self._sessions, self._users, session_id, now=self._clock.now()
        )

    async def log_out(self, session_id: SessionId) -> Session:
        return await self._finish(session_id, SessionEvent.LOG_OUT)

    async def revoke_all_of(self, user_id: UserId) -> int:
        """Revoke every active session of a user; return how many."""
        target = SESSION_STATE_MACHINE.apply(SessionState.ACTIVE, SessionEvent.REVOKE)
        return await self._sessions.finish_all_of_user(
            user_id, target=target, now=self._clock.now()
        )

    async def revoke_others_of(self, user_id: UserId, *, keep: SessionId) -> int:
        """Revoke every active session of a user but `keep`; return how many."""
        target = SESSION_STATE_MACHINE.apply(SessionState.ACTIVE, SessionEvent.REVOKE)
        return await self._sessions.finish_others_of_user(
            user_id, keep=keep, target=target, now=self._clock.now()
        )

    async def _finish(self, session_id: SessionId, event: SessionEvent) -> Session:
        now = self._clock.now()
        target = SESSION_STATE_MACHINE.apply(SessionState.ACTIVE, event)
        finished = await self._sessions.finish(session_id, target=target, now=now)
        if finished is not None:
            return finished
        current = await self._sessions.find_by_id(session_id)
        if current is None:
            raise not_found(ResourceKindName.SESSION, "No session has this ID.")
        raise lost_transition_error(SESSION_STATE_MACHINE, current.observed_state(now), event)
