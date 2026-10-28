"""Account administration: list, approve, reject, disable and enable users
(administrators only).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.responses import AccountPermissionEvent, UserBody
from dmw.kernel.ids import UserId

users_router = APIRouter(prefix="/accounts/users", tags=["accounts"])

_STATE_CHANGE_RESPONSES: dict[int | str, dict[str, object]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such account."),
    409: problem_response_documentation(
        "`illegal_state_transition`: not in a state that allows it (already decided)."
    ),
}


@users_router.get("", summary="All accounts", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def list_users(principal: CurrentPrincipal, accounts: Accounts) -> list[UserBody]:
    return [UserBody.of(user) for user in await accounts.users.list_users(principal)]


@users_router.get(
    "/pending",
    summary="Registrations waiting for an administrator, oldest first",
    responses=AUTHENTICATED_ROUTE_RESPONSES,
)
async def list_pending_users(principal: CurrentPrincipal, accounts: Accounts) -> list[UserBody]:
    return [UserBody.of(user) for user in await accounts.users.list_pending(principal)]


class SignUpNotificationPreference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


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
