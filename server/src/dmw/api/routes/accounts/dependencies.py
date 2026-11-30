"""FastAPI dependencies of the accounts routes: the module, the session, the principal.

A request authenticates with `Authorization: Bearer <token>` (API clients) or with the
session cookie (browsers). If both are present, the bearer token decides. A cookie
session must also send `X-CSRF-Token` on every unsafe method. A browser tab that knows its
session sends that session's tag (`X-DMW-Session`, or the `dmw_session` query parameter
where a request can't carry a header); a request whose cookie holds another session, after
another tab's sign-in replaced it, is refused before anything is read for it.

This module has no `from __future__ import annotations`: FastAPI reads the annotations
of dependencies at runtime.
"""

from dataclasses import dataclass
from typing import Annotated, Final

from fastapi import Depends, Request

from dmw.accounts import (
    AccountsModule,
    AuthenticatedSession,
    ClientAddress,
    Principal,
    SecretToken,
    SessionTransport,
    csrf_token_matches,
    session_tag_for,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.kernel.errors import DmwError, ErrorCode

CSRF_TOKEN_HEADER: Final = "X-CSRF-Token"  # noqa: S105 - a header name, not a secret
SESSION_TAG_HEADER: Final = "X-DMW-Session"
SESSION_TAG_PARAMETER: Final = "dmw_session"
ANOTHER_SESSION_REASON: Final = "another_session"
_BEARER_SCHEME: Final = "bearer"
_SAFE_METHODS: Final = frozenset({"GET", "HEAD", "OPTIONS"})

AUTHENTICATED_ROUTE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    401: problem_response_documentation("No valid session: `authentication_required`."),
    403: problem_response_documentation(
        "`permission_denied`, or `csrf_token_invalid` for a cookie session."
    ),
}
"""OpenAPI documentation shared by every route that needs a session."""


def client_address(request: Request) -> ClientAddress:
    """The client's address for throttling. Behind the web container, uvicorn takes it from
    X-Forwarded-For of trusted proxies only (server.trusted_proxy_addresses)."""
    return ClientAddress(request.client.host if request.client is not None else "unknown")


async def accounts_module(request: Request) -> AccountsModule:
    """The accounts module, with its indexes in place. Creating them is an explicit step
    run before the first accounts operation (a no-op afterwards), not at startup: the
    server starts while MongoDB is down, and a request then fails with 503 instead."""
    accounts = application_resources(request).accounts
    await accounts.ensure_storage_ready()
    return accounts


Accounts = Annotated[AccountsModule, Depends(accounts_module)]


@dataclass(frozen=True, slots=True)
class PresentedSession:
    """The session a request presented, with the token it presented it by."""

    authenticated: AuthenticatedSession
    token: SecretToken


def _no_session(*, message: str) -> DmwError:
    return DmwError(ErrorCode.AUTHENTICATION_REQUIRED, message)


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


async def presented_session(request: Request, accounts: Accounts) -> PresentedSession:
    authorization = request.headers.get("Authorization")
    if authorization is not None:
        scheme, _, credentials = authorization.partition(" ")
        if scheme.lower() != _BEARER_SCHEME or not credentials.strip():
            raise _no_session(message="Send the session token as 'Authorization: Bearer <token>'.")
        token = SecretToken(credentials.strip())
        transport = SessionTransport.BEARER
    else:
        cookie_value = request.cookies.get(accounts.settings.session_cookie.name)
        if cookie_value is None:
            raise _no_session(message="Log in first; the request carries no session.")
        token = SecretToken(cookie_value)
        transport = SessionTransport.COOKIE
    authenticated = await accounts.sessions.authenticate(token, transport)
    if transport is SessionTransport.COOKIE:
        require_presented_session_tag(
            authenticated,
            request.headers.get(SESSION_TAG_HEADER)
            or request.query_params.get(SESSION_TAG_PARAMETER),
        )
    if transport is SessionTransport.COOKIE and request.method not in _SAFE_METHODS:
        presented_csrf_token = request.headers.get(CSRF_TOKEN_HEADER)
        if presented_csrf_token is None or not csrf_token_matches(token, presented_csrf_token):
            raise DmwError(
                ErrorCode.CSRF_TOKEN_INVALID,
                f"A cookie session must send its CSRF token in the {CSRF_TOKEN_HEADER} header.",
                details={"header": CSRF_TOKEN_HEADER},
            )
    return PresentedSession(authenticated=authenticated, token=token)


CurrentSession = Annotated[PresentedSession, Depends(presented_session)]


async def current_principal(session: CurrentSession) -> Principal:
    return session.authenticated.principal


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
