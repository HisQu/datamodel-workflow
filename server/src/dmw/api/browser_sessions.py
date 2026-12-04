"""The browser-session binding: which session a request acts in, and where it goes when it
can't act in one (accounts.md, "Browser-session binding"). The one owner of that decision:
every route that reads a session asks `enter` and renders the outcome in its own medium (an
HTTP answer, a redirect, a socket close); none decides on its own.

Every browser tab shares the one session cookie, so another tab's sign-in replaces it. A tab
names the session it knows in every request: `X-DMW-Session`, or the `dmw_session` query
parameter where the browser requests by itself (a picture, a download, the live socket's
upgrade, a continuation the sign-in page sends the browser to). An API client sends a bearer
token, which decides alone. `outcome_of` is the table.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Final
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dmw.accounts import (
    AccountsModule,
    AuthenticatedSession,
    SecretToken,
    SessionTransport,
    session_tag_for,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from starlette.requests import HTTPConnection

SESSION_TAG_HEADER: Final = "X-DMW-Session"
SESSION_TAG_PARAMETER: Final = "dmw_session"
ANOTHER_SESSION_REASON: Final = "another_session"
"""The cookie holds another session than the one the request names."""
SESSION_ENDED_REASON: Final = "session_ended"
"""The session the request relies on is gone: no cookie, or it expired or was revoked."""
SESSION_TAG_REQUIRED_REASON: Final = "session_tag_required"
"""The request named no session though the cookie holds one: a tab of an older build."""
_BEARER_SCHEME: Final = "bearer"


class Door(Enum):
    """Where a request comes in."""

    API = "api"
    """The web app's own requests: REST, downloads, pictures, the live socket's upgrade."""
    SESSION_CHECK = "session_check"
    """`GET /accounts/sessions/current`, by which a tab learns its session."""
    BROWSER_ENTRY = "browser_entry"
    """A page the browser opens by itself, or the sign-in page continues to: the companion
    sign-in bridge, an HTML IRI."""


class Named(Enum):
    """What the request names."""

    BEARER = "bearer"
    """A bearer token: it is the credential; the cookie is not read."""
    TAG = "tag"
    """Its tab's session, by tag: a tab's request, or the sign-in page's continuation."""
    NOTHING = "nothing"
    """No session: the session check, a page opened from elsewhere (the sign-in engine's
    redirect, an outside link), or a tab of a build from before tags."""


class Credential(Enum):
    """The state of the credential the request relies on: its bearer token, else the cookie."""

    CURRENT = "current"
    """Authenticates, and holds the session the request names, if it names one."""
    OTHER = "other"
    """The cookie authenticates, but holds another session than the named one: another tab
    signed in since."""
    MISSING = "missing"
    """No cookie, or a bearer header that names no token."""
    ENDED = "ended"
    """No longer authenticates: the session expired or was revoked."""


class Outcome(Enum):
    """Where the request goes."""

    PROCEED = "proceed"
    """On, in the session."""
    REFUSE = "refuse"
    """The session ended: 401, a socket accepted and closed with 4401, the sign-in engine
    told no. The tab signs in again."""
    RELOAD = "reload"
    """Out of step: 400 `malformed_request`, a socket whose handshake fails. Only a tab of a
    build from before tags gets it; that build offers the reload of the newer build (F89)."""
    ASK = "ask"
    """To the sign-in page, which asks "Continue as …?" before it goes on."""
    SIGN_IN = "sign_in"
    """To the sign-in page, which asks to sign in before it goes on."""


def outcome_of(door: Door, named: Named, credential: Credential) -> Outcome:
    """The table (accounts.md, "Browser-session binding")."""
    if named is not Named.NOTHING or door is Door.SESSION_CHECK:
        return Outcome.PROCEED if credential is Credential.CURRENT else Outcome.REFUSE
    if door is Door.BROWSER_ENTRY:
        return Outcome.ASK if credential is Credential.CURRENT else Outcome.SIGN_IN
    return Outcome.RELOAD if credential is Credential.CURRENT else Outcome.REFUSE


@dataclass(frozen=True, slots=True)
class PresentedSession:
    """A request that proceeds: its session and the credential it presented it by."""

    authenticated: AuthenticatedSession
    token: SecretToken
    transport: SessionTransport


@dataclass(frozen=True, slots=True)
class Turned:
    """A request that doesn't proceed: where it goes, and why."""

    outcome: Outcome
    named: Named
    credential: Credential

    @property
    def to_sign_in_page(self) -> bool:
        return self.outcome in {Outcome.ASK, Outcome.SIGN_IN}

    @property
    def reason(self) -> str:
        if self.outcome is Outcome.RELOAD:
            return SESSION_TAG_REQUIRED_REASON
        if self.credential is Credential.OTHER:
            return ANOTHER_SESSION_REASON
        return SESSION_ENDED_REASON

    def refusal(self) -> DmwError:
        """What an HTTP answer says."""
        if self.outcome is Outcome.RELOAD:
            return DmwError(
                ErrorCode.MALFORMED_REQUEST,
                f"A browser request names its tab's session in {SESSION_TAG_HEADER}: reload.",
                details={"reason": self.reason},
            )
        if self.credential is Credential.OTHER:
            message = "The session cookie holds another session than this tab's: sign in again."
        elif self.named is Named.BEARER and self.credential is Credential.MISSING:
            message = "Send the session token as 'Authorization: Bearer <token>'."
        else:
            message = "Log in first; the session is missing or has ended."
        return DmwError(ErrorCode.AUTHENTICATION_REQUIRED, message, details={"reason": self.reason})


def presented_session_tag(connection: HTTPConnection) -> str | None:
    """The tag a request names: its header, else its query parameter; `None` only when it
    sends neither. An empty one still names a session, which no session is, so it is refused,
    never read as naming none."""
    if SESSION_TAG_HEADER in connection.headers:
        return connection.headers[SESSION_TAG_HEADER]
    return connection.query_params.get(SESSION_TAG_PARAMETER)


def handed_on(address: str, connection: HTTPConnection) -> str:
    """The web app's `address` a browser entry that proceeded sends the browser to, naming
    the session the entry named: the page's session check names it in turn (the table's
    session check row), so a session another tab signed in meanwhile is refused there, not
    taken over. An entry that named none (an API client's) hands on nothing."""
    if "Authorization" in connection.headers:
        return address
    tag = presented_session_tag(connection)
    if tag is None:
        return address
    parts = urlsplit(address)
    query = urlencode(
        [*parse_qsl(parts.query, keep_blank_values=True), (SESSION_TAG_PARAMETER, tag)]
    )
    return urlunsplit(parts._replace(query=query))


async def enter(
    connection: HTTPConnection, accounts: AccountsModule, door: Door
) -> PresentedSession | Turned:
    """The outcome for a request coming in at `door`, with its session when it proceeds."""
    authorization = connection.headers.get("Authorization")
    if authorization is not None:
        scheme, _, credentials = authorization.partition(" ")
        named_token = scheme.lower() == _BEARER_SCHEME and credentials.strip() != ""
        return await _settle(
            accounts,
            door,
            Named.BEARER,
            SecretToken(credentials.strip()) if named_token else None,
            SessionTransport.BEARER,
            tag=None,
        )
    tag = presented_session_tag(connection)
    cookie = connection.cookies.get(accounts.settings.session_cookie.name)
    return await _settle(
        accounts,
        door,
        Named.NOTHING if tag is None else Named.TAG,
        None if cookie is None else SecretToken(cookie),
        SessionTransport.COOKIE,
        tag=tag,
    )


async def _settle(  # noqa: PLR0913 - one row of the table: its door, what it names, its credential
    accounts: AccountsModule,
    door: Door,
    named: Named,
    token: SecretToken | None,
    transport: SessionTransport,
    *,
    tag: str | None,
) -> PresentedSession | Turned:
    if token is None:
        return Turned(outcome_of(door, named, Credential.MISSING), named, Credential.MISSING)
    try:
        authenticated = await accounts.sessions.authenticate(token, transport)
    except DmwError as error:
        if error.code is not ErrorCode.AUTHENTICATION_REQUIRED:
            raise
        return Turned(outcome_of(door, named, Credential.ENDED), named, Credential.ENDED)
    credential = (
        Credential.OTHER
        if tag is not None and tag != session_tag_for(authenticated.session.id)
        else Credential.CURRENT
    )
    outcome = outcome_of(door, named, credential)
    if outcome is Outcome.PROCEED:
        return PresentedSession(authenticated=authenticated, token=token, transport=transport)
    return Turned(outcome, named, credential)
