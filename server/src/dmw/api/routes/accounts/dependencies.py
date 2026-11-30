"""FastAPI dependencies of the accounts routes: the module, the session, the principal.

A request authenticates with `Authorization: Bearer <token>` (API clients) or with the
session cookie (browsers). If both are present, the bearer token decides. A cookie request
names its browser tab's session (`dmw.api.browser_sessions`), and a cookie session must also
send `X-CSRF-Token` on every unsafe method.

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
)
from dmw.api.browser_sessions import (
    SESSION_TAG_REQUIRED_REASON,
    bound_cookie_session,
    presented_session_tag,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.kernel.errors import DmwError, ErrorCode

CSRF_TOKEN_HEADER: Final = "X-CSRF-Token"  # noqa: S105 - a header name, not a secret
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


async def _presented(
    request: Request, accounts: AccountsModule, *, tag_required: bool
) -> PresentedSession:
    authorization = request.headers.get("Authorization")
    if authorization is None:
        authenticated, token = await bound_cookie_session(
            request, accounts, tag_required=tag_required
        )
        if request.method not in _SAFE_METHODS:
            presented_csrf_token = request.headers.get(CSRF_TOKEN_HEADER)
            if presented_csrf_token is None or not csrf_token_matches(token, presented_csrf_token):
                raise DmwError(
                    ErrorCode.CSRF_TOKEN_INVALID,
                    f"A cookie session must send its CSRF token in the {CSRF_TOKEN_HEADER} header.",
                    details={"header": CSRF_TOKEN_HEADER},
                )
        return PresentedSession(authenticated=authenticated, token=token)
    scheme, _, credentials = authorization.partition(" ")
    if scheme.lower() != _BEARER_SCHEME or not credentials.strip():
        raise DmwError(
            ErrorCode.AUTHENTICATION_REQUIRED,
            "Send the session token as 'Authorization: Bearer <token>'.",
        )
    token = SecretToken(credentials.strip())
    authenticated = await accounts.sessions.authenticate(token, SessionTransport.BEARER)
    return PresentedSession(authenticated=authenticated, token=token)


async def presented_session(request: Request, accounts: Accounts) -> PresentedSession:
    """The request's session: its bearer token, or its cookie bound to the tab's session."""
    return await _presented(request, accounts, tag_required=True)


async def checked_session(request: Request, accounts: Accounts) -> PresentedSession:
    """The session check, by which a browser tab learns its session and its tag: the one
    cookie request that may name no session."""
    return await _presented(request, accounts, tag_required=False)


async def entry_session(request: Request, accounts: AccountsModule) -> PresentedSession | None:
    """The session of an entry the browser makes on its own: the companion engine's redirect,
    an IRI opened from elsewhere, or the sign-in page's continuation of one. `None` only when
    it names no session: the caller then sends the browser to the sign-in page, which asks
    before it goes on as the account signed in there. A continuation names its tab's session;
    when that session can't be read (another tab signed in, it expired, the cookie is gone),
    it is refused like any request (`AUTHENTICATION_REQUIRED`) and ends: nothing resumes it
    as another account."""
    if presented_session_tag(request) is not None:
        return await presented_session(request, accounts)
    try:
        return await presented_session(request, accounts)
    except DmwError as error:
        if error.code is ErrorCode.AUTHENTICATION_REQUIRED or (
            error.details.get("reason") == SESSION_TAG_REQUIRED_REASON
        ):
            return None
        raise


CurrentSession = Annotated[PresentedSession, Depends(presented_session)]
SessionCheck = Annotated[PresentedSession, Depends(checked_session)]


async def current_principal(session: CurrentSession) -> Principal:
    return session.authenticated.principal


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
