"""Account administration: list, approve, reject, disable and enable users
(administrators only); and a person's own account: its name, its password and sign-up
notifications.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from dmw.accounts import AccountWait
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
    CurrentSession,
    client_address,
)
from dmw.api.routes.accounts.requests import RequestBody, display_name_of, password_of
from dmw.api.routes.accounts.responses import AccountPermissionEvent, InvitationOfferBody, UserBody
from dmw.kernel.ids import UserId

users_router = APIRouter(prefix="/accounts/users", tags=["accounts"])

_STATE_CHANGE_RESPONSES: dict[int | str, dict[str, object]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such account."),
    409: problem_response_documentation(
        "`illegal_state_transition`: not in a state that allows it (already decided)."
    ),
}


class AccountBody(UserBody):
    waits_for: AccountWait | None = Field(
        description="What a pending account waits for now (F133); None for the others."
    )


@users_router.get("", summary="All accounts", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def list_users(principal: CurrentPrincipal, accounts: Accounts) -> list[AccountBody]:
    return [
        AccountBody(
            **UserBody.of(user).model_dump(), waits_for=await accounts.onboarding.wait_of(user)
        )
        for user in await accounts.users.list_users(principal)
    ]


class PendingAccountBody(UserBody):
    waits_for: AccountWait = Field(
        description="What the account waits for now; `approval` is the administrator's (F133)."
    )
    invitation: InvitationOfferBody | None = Field(
        description="The invitation the account came from: who invited whom into what (F133)."
    )


@users_router.get(
    "/pending",
    summary="Registrations waiting for an administrator, oldest first",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_pending_users(
    principal: CurrentPrincipal, accounts: Accounts
) -> list[PendingAccountBody]:
    pending = await accounts.users.list_pending(principal)
    offers = await accounts.invitations.offers_accepted_by(principal, [user.id for user in pending])
    now = accounts.clock.now()
    return [
        PendingAccountBody(
            **UserBody.of(user).model_dump(),
            waits_for=await accounts.onboarding.waits_for(user),
            invitation=InvitationOfferBody.of_offer(offers[user.id], now=now)
            if user.id in offers
            else None,
        )
        for user in pending
    ]


class SignUpNotificationPreference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class DisplayNameChange(RequestBody):
    display_name: str


@users_router.put(
    "/me/display-name",
    summary="Rename your own account",
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        422: problem_response_documentation(
            "`invalid_value`: the name is empty or too long, as at sign-up."
        ),
    },
)
async def change_display_name(
    body: DisplayNameChange, principal: CurrentPrincipal, accounts: Accounts
) -> UserBody:
    name = display_name_of(body.display_name)
    return UserBody.of(await accounts.own_account.change_display_name(principal, name))


class PasswordChange(RequestBody):
    current_password: SecretStr
    new_password: SecretStr


@users_router.put(
    "/me/password",
    summary="Change your own password; ends every other session and revokes your connectors",
    status_code=HTTPStatus.NO_CONTENT,
    responses={
        **AUTHENTICATED_ROUTE_RESPONSES,
        401: problem_response_documentation(
            "`authentication_required`: no valid session; `invalid_credentials`: the current "
            "password is wrong, counted as a failed login."
        ),
        422: problem_response_documentation(
            "`invalid_value`: the new password is too short or too long, as at sign-up."
        ),
        429: problem_response_documentation("`rate_limited`: logins back off; wait and retry."),
    },
)
async def change_password(
    body: PasswordChange, request: Request, session: CurrentSession, accounts: Accounts
) -> None:
    await accounts.own_account.change_password(
        session.authenticated,
        password_of(body.current_password),
        password_of(body.new_password),
        client_address=client_address(request),
    )


@users_router.get("/me/sign-up-notifications", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def notification_preference(
    principal: CurrentPrincipal, accounts: Accounts
) -> SignUpNotificationPreference:
    return SignUpNotificationPreference(
        enabled=await accounts.users.notification_preference(principal)
    )


@users_router.put("/me/sign-up-notifications", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def set_notification_preference(
    body: SignUpNotificationPreference, principal: CurrentPrincipal, accounts: Accounts
) -> SignUpNotificationPreference:
    enabled = await accounts.users.set_notification_preference(principal, enabled=body.enabled)
    return SignUpNotificationPreference(enabled=enabled)


@users_router.post(
    "/{user_id}/approve",
    summary="Approve a registration; its owner gets a mail and can sign in",
    responses=_STATE_CHANGE_RESPONSES,
)
async def approve_user(user_id: str, principal: CurrentPrincipal, accounts: Accounts) -> UserBody:
    return UserBody.of(await accounts.users.approve(principal, UserId.parse(user_id)))


@users_router.post(
    "/{user_id}/reject", summary="Turn a registration down", responses=_STATE_CHANGE_RESPONSES
)
async def reject_user(user_id: str, principal: CurrentPrincipal, accounts: Accounts) -> UserBody:
    return UserBody.of(await accounts.users.reject(principal, UserId.parse(user_id)))


@users_router.post(
    "/{user_id}/disable",
    summary="Disable an account and end its sessions",
    responses=_STATE_CHANGE_RESPONSES,
)
async def disable_user(user_id: str, principal: CurrentPrincipal, accounts: Accounts) -> UserBody:
    return UserBody.of(await accounts.users.disable(principal, UserId.parse(user_id)))


@users_router.post(
    "/{user_id}/enable", summary="Enable a disabled account", responses=_STATE_CHANGE_RESPONSES
)
async def enable_user(user_id: str, principal: CurrentPrincipal, accounts: Accounts) -> UserBody:
    return UserBody.of(await accounts.users.enable(principal, UserId.parse(user_id)))


@users_router.get("/permission-history", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def account_permission_history(
    principal: CurrentPrincipal,
    accounts: Accounts,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
) -> list[AccountPermissionEvent]:
    return [
        AccountPermissionEvent.of(change)
        for change in await accounts.permission_history.account_history(principal, limit=limit)
    ]
