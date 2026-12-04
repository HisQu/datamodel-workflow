"""FastAPI dependencies of the accounts routes: the module, the session, the principal.

Which session a request acts in is decided in one place, `dmw.api.browser_sessions` (a bearer
token, or the cookie bound to the browser tab's session); these dependencies render its outcome
as an HTTP answer. A cookie session must also send `X-CSRF-Token` on every unsafe method.

This module has no `from __future__ import annotations`: FastAPI reads the annotations
of dependencies at runtime.
"""

from typing import Annotated, Final

from fastapi import Depends, Request

from dmw.accounts import (
    AccountsModule,
    ClientAddress,
    Principal,
    SessionTransport,
    csrf_token_matches,
)
from dmw.api.browser_sessions import Door, PresentedSession, Turned, enter
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

CSRF_TOKEN_HEADER: Final = "X-CSRF-Token"  # noqa: S105 - a header name, not a secret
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


async def _proceeding(request: Request, accounts: AccountsModule, door: Door) -> PresentedSession:
    entered = await enter(request, accounts, door)
    if isinstance(entered, Turned):
        raise entered.refusal()
    if entered.transport is SessionTransport.COOKIE and request.method not in _SAFE_METHODS:
        presented_csrf_token = request.headers.get(CSRF_TOKEN_HEADER)
        if presented_csrf_token is None or not csrf_token_matches(
            entered.token, presented_csrf_token
        ):
            raise DmwError(
                ErrorCode.CSRF_TOKEN_INVALID,
                f"A cookie session must send its CSRF token in the {CSRF_TOKEN_HEADER} header.",
                details={"header": CSRF_TOKEN_HEADER},
            )
    return entered


async def presented_session(request: Request, accounts: Accounts) -> PresentedSession:
    """The session of a request of the web app or an API client, or its refusal."""
    return await _proceeding(request, accounts, Door.API)


async def checked_session(request: Request, accounts: Accounts) -> PresentedSession:
    """The session check, by which a browser tab learns its session and its tag."""
    return await _proceeding(request, accounts, Door.SESSION_CHECK)


CurrentSession = Annotated[PresentedSession, Depends(presented_session)]
SessionCheck = Annotated[PresentedSession, Depends(checked_session)]


async def current_principal(session: CurrentSession) -> Principal:
    return session.authenticated.principal


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
