"""The browser-facing half of the sign-in bridge for companion apps (ADR-0024).

The OIDC engine sends the browser here twice: to log in (`urls.login`) and to consent
(`urls.consent`). Both are plain redirects, so a challenge is the only thing in the URL, and
the engine, not the browser, says who the user is. Built provisionally, awaiting acceptance.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final
from urllib.parse import quote

from fastapi import APIRouter, Query, Request
from fastapi.responses import RedirectResponse

from dmw.accounts import (
    SIGN_IN_PAGE,
    AccountsModule,
    AuthenticatedSession,
    CompanionLoginService,
)
from dmw.api.paths import api_path
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import Accounts, presented_session
from dmw.kernel.errors import DmwError, ErrorCode

companion_sign_in_router = APIRouter(prefix="/accounts/companion", tags=["accounts"])

_BRIDGE_UNAVAILABLE: Final[dict[int | str, dict[str, object]]] = {
    503: problem_response_documentation("`dependency_unavailable`: the sign-in engine is down."),
    404: problem_response_documentation("`resource_not_found`: the sign-in request is unknown."),
}
LOGIN_PATH: Final = "/accounts/companion/login"
SIGN_IN_RETURN_PARAMETER: Final = "companion_login"
"""The web app's sign-in page sends the browser back to this API path after it signed in."""


async def _session_of(request: Request, accounts: AccountsModule) -> AuthenticatedSession | None:
    """The session of the tab that sent the browser here, bound like every other request's.
    The engine's own redirect names no tab, so it goes to the sign-in page, which continues
    here with its tab's session (or signs in first)."""
    try:
        return (await presented_session(request, accounts)).authenticated
    except DmwError as error:
        if error.code is ErrorCode.AUTHENTICATION_REQUIRED:
            return None
        raise


def _bridge(accounts: AccountsModule) -> CompanionLoginService:
    if accounts.companion_login is None:
        raise DmwError(ErrorCode.RESOURCE_NOT_FOUND, "Sign-in for companion apps is not set up.")
    return accounts.companion_login


@companion_sign_in_router.get(
    "/login",
    summary="Engine login: sign the DMW account in to a companion app",
    status_code=303,
    responses=_BRIDGE_UNAVAILABLE,
    response_class=RedirectResponse,
)
async def log_in_companion(
    challenge: Annotated[str, Query(alias="login_challenge", min_length=1, max_length=2048)],
    request: Request,
    accounts: Accounts,
) -> RedirectResponse:
    bridge = _bridge(accounts)
    session = await _session_of(request, accounts)
    if session is None:
        # Back to this URL once the web app's sign-in page has a DMW session.
        here = f"{api_path(LOGIN_PATH)}?login_challenge={quote(challenge, safe='')}"
        return RedirectResponse(
            f"{SIGN_IN_PAGE}?{SIGN_IN_RETURN_PARAMETER}={quote(here, safe='')}", status_code=303
        )
    return RedirectResponse(await bridge.complete_login(challenge, session.user), status_code=303)


@companion_sign_in_router.get(
    "/logout",
    summary="Engine logout: confirm an app-initiated logout",
    status_code=303,
    responses=_BRIDGE_UNAVAILABLE,
    response_class=RedirectResponse,
)
async def log_out_companion(
    challenge: Annotated[str, Query(alias="logout_challenge", min_length=1, max_length=2048)],
    accounts: Accounts,
) -> RedirectResponse:
    return RedirectResponse(await _bridge(accounts).complete_logout(challenge), status_code=303)


@companion_sign_in_router.get(
    "/consent",
    summary="Engine consent: release the pseudonymous claim to a first-party companion app",
    status_code=303,
    responses=_BRIDGE_UNAVAILABLE,
    response_class=RedirectResponse,
)
async def consent_companion(
    challenge: Annotated[str, Query(alias="consent_challenge", min_length=1, max_length=2048)],
    accounts: Accounts,
) -> RedirectResponse:
    return RedirectResponse(await _bridge(accounts).complete_consent(challenge), status_code=303)
