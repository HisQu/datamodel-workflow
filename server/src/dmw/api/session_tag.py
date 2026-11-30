"""Which session a browser tab's request belongs to (accounts.md, Transports).

Every tab shares the one session cookie, so another tab's sign-in replaces it. A tab that
knows its session sends that session's tag: `X-DMW-Session`, or the `dmw_session` query
parameter where the browser requests by itself (an image, a download, the live socket's
upgrade). A request whose cookie holds another session is refused before anything is read
for it. Outside the route packages: the accounts dependency and the live socket both use it.
"""

from typing import Final

from dmw.accounts import AuthenticatedSession, session_tag_for
from dmw.kernel.errors import DmwError, ErrorCode

SESSION_TAG_HEADER: Final = "X-DMW-Session"
SESSION_TAG_PARAMETER: Final = "dmw_session"
ANOTHER_SESSION_REASON: Final = "another_session"


def require_presented_session_tag(
    authenticated: AuthenticatedSession, presented: str | None
) -> None:
    """Refuse a cookie session other than the one the browser tab knows. Without a tag (the
    tab knows no session yet: the session check, a sign-in) the cookie decides."""
    if presented is not None and presented != session_tag_for(authenticated.session.id):
        raise DmwError(
            ErrorCode.AUTHENTICATION_REQUIRED,
            "The session cookie holds another session than this tab's: sign in again.",
            details={"reason": ANOTHER_SESSION_REASON},
        )
