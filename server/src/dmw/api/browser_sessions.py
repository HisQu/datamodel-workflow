"""Browser sessions: the session cookie, bound to the session the browser tab knows
(accounts.md, Transports). The one place that authenticates a session cookie.

Every tab shares the one cookie, so another tab's sign-in replaces it. A tab sends the tag of
the session it knows with every request: `X-DMW-Session`, or the `dmw_session` query parameter
where the browser requests by itself (an image, a download, the live socket's upgrade, a
continuation the sign-in page sends the browser to). A cookie request with another session's
tag is refused as from an ended session. One without a tag is refused as malformed: only a tab
of a build from before tags sends one, and that build reads the refusal as a sign that a newer
build is served, so it offers to reload (F89). Only the session check, by which a tab learns
its session, may come without one. Outside the route packages: the accounts dependency and the
live socket both use it.
"""

from typing import Final

from starlette.requests import HTTPConnection

from dmw.accounts import (
    AccountsModule,
    AuthenticatedSession,
    SecretToken,
    SessionTransport,
    session_tag_for,
)
from dmw.kernel.errors import DmwError, ErrorCode

SESSION_TAG_HEADER: Final = "X-DMW-Session"
SESSION_TAG_PARAMETER: Final = "dmw_session"
ANOTHER_SESSION_REASON: Final = "another_session"
"""The cookie holds another session than the tab's: the tab's session has ended."""
SESSION_TAG_REQUIRED_REASON: Final = "session_tag_required"
"""The request named no session: a tab of an older build, which reloads."""


def names_another_session(error: DmwError) -> bool:
    """Whether a refusal says the request named another session than the cookie's."""
    return error.details.get("reason") == ANOTHER_SESSION_REASON


def names_no_session(error: DmwError) -> bool:
    """Whether a refusal says only that the request came with no session of its own: no
    cookie, an ended one, or no tag. Not when it named another session than the cookie's."""
    if names_another_session(error):
        return False
    return error.code is ErrorCode.AUTHENTICATION_REQUIRED or (
        error.details.get("reason") == SESSION_TAG_REQUIRED_REASON
    )


def presented_session_tag(connection: HTTPConnection) -> str | None:
    """The tag a request names: its header, else its query parameter."""
    return connection.headers.get(SESSION_TAG_HEADER) or connection.query_params.get(
        SESSION_TAG_PARAMETER
    )


async def bound_cookie_session(
    connection: HTTPConnection, accounts: AccountsModule, *, tag_required: bool = True
) -> tuple[AuthenticatedSession, SecretToken]:
    """The cookie's session, when it is the one the request names. Raises
    `AUTHENTICATION_REQUIRED` without a cookie or a valid session and for another session's
    tag, and `MALFORMED_REQUEST` without a tag (unless `tag_required` is false: the session
    check)."""
    cookie = connection.cookies.get(accounts.settings.session_cookie.name)
    if cookie is None:
        raise DmwError(
            ErrorCode.AUTHENTICATION_REQUIRED, "Log in first; the request carries no session."
        )
    token = SecretToken(cookie)
    authenticated = await accounts.sessions.authenticate(token, SessionTransport.COOKIE)
    presented = presented_session_tag(connection)
    if presented is None and tag_required:
        raise DmwError(
            ErrorCode.MALFORMED_REQUEST,
            f"A browser request names its tab's session in {SESSION_TAG_HEADER}: reload the page.",
            details={"reason": SESSION_TAG_REQUIRED_REASON},
        )
    if presented is not None and presented != session_tag_for(authenticated.session.id):
        raise DmwError(
            ErrorCode.AUTHENTICATION_REQUIRED,
            "The session cookie holds another session than this tab's: sign in again.",
            details={"reason": ANOTHER_SESSION_REASON},
        )
    return authenticated, token
