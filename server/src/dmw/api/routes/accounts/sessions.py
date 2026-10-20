"""First-administrator setup, login, the current session and logout.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus

from fastapi import APIRouter, Request, Response

from dmw.accounts import (
    AccountsModule,
    EmailAddress,
    InstallationResource,
    SessionTransport,
    StartedSession,
)
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentSession,
    client_address,
)
from dmw.api.routes.accounts.requests import (
    FirstAdministratorSetupBody,
    LoginBody,
    display_name_of,
    password_of,
    token_of,
)
from dmw.api.routes.accounts.responses import (
    FirstAdministratorStatusBody,
    SessionBody,
    StartedSessionBody,
    UserBody,
)

sessions_router = APIRouter(prefix="/accounts", tags=["accounts"])


@sessions_router.get("/first-administrator", summary="Whether first-administrator setup is open")
async def report_first_administrator_setup(accounts: Accounts) -> FirstAdministratorStatusBody:
    return FirstAdministratorStatusBody(setup_open=await accounts.first_administrator.is_open())


@sessions_router.post(
    "/first-administrator",
    summary="Create the first administrator with the configured setup token, once",
    status_code=HTTPStatus.CREATED,
    responses={
        401: problem_response_documentation("Wrong setup token: `invalid_credentials`."),
        409: problem_response_documentation(
            "`first_administrator_setup_closed`: no token configured, or done already."
        ),
    },
)
async def set_up_first_administrator(
    body: FirstAdministratorSetupBody, accounts: Accounts
) -> UserBody:
    user = await accounts.first_administrator.set_up(
        token_of(body.setup_token),
        email=EmailAddress.parse(body.email),
        password=password_of(body.password),
        display_name=display_name_of(body.display_name),
    )
    return UserBody.of(user)


@sessions_router.post(
    "/sessions",
    summary="Log in with email and password",
    status_code=HTTPStatus.CREATED,
    responses={
        401: problem_response_documentation("`invalid_credentials`."),
        403: problem_response_documentation("`account_disabled`."),
        429: problem_response_documentation(
            "`rate_limited`: too many failed logins for this email or address; wait "
            "`retry_after_seconds`."
        ),
    },
)
async def log_in(
    body: LoginBody, request: Request, response: Response, accounts: Accounts
) -> StartedSessionBody:
    started = await accounts.sessions.log_in_with_password(
        body.credentials(), body.transport, client_address=client_address(request)
    )
    if started.session.transport is SessionTransport.COOKIE:
        _set_session_cookie(response, accounts, started)
    installation_actions = await accounts.access.permitted_actions(
        started.principal, InstallationResource()
    )
    return StartedSessionBody.of(started, installation_actions)


@sessions_router.get(
    "/sessions/current",
    summary="The current session and its user",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def report_current_session(session: CurrentSession, accounts: Accounts) -> SessionBody:
    authenticated = session.authenticated
    return SessionBody.of(
        authenticated.session,
        authenticated.user,
        session.token,
        await accounts.access.permitted_actions(authenticated.principal, InstallationResource()),
    )


@sessions_router.delete(
    "/sessions/current",
    summary="Log out",
    status_code=HTTPStatus.NO_CONTENT,
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def log_out(session: CurrentSession, response: Response, accounts: Accounts) -> None:
    await accounts.sessions.log_out(session.authenticated.session.id)
    if session.authenticated.session.transport is SessionTransport.COOKIE:
        cookie = accounts.settings.session_cookie
        response.delete_cookie(
            cookie.name,
            path="/",
            secure=cookie.secure,
            httponly=True,
            samesite=cookie.same_site.value,
        )


def _set_session_cookie(
    response: Response, accounts: AccountsModule, started: StartedSession
) -> None:
    cookie = accounts.settings.session_cookie
    response.set_cookie(
        cookie.name,
        started.token.value,
        expires=started.session.expires_at,
        path="/",
        secure=cookie.secure,
        httponly=True,
        samesite=cookie.same_site.value,
    )
