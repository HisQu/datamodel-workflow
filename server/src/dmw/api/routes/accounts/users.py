"""Account administration: list, disable and enable users (administrators only).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter

from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.responses import UserBody
from dmw.kernel.ids import UserId

users_router = APIRouter(prefix="/accounts/users", tags=["accounts"])

_STATE_CHANGE_RESPONSES: dict[int | str, dict[str, object]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: no such account."),
    409: problem_response_documentation("`illegal_state_transition`: already in that state."),
}


@users_router.get("", summary="All accounts", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def list_users(principal: CurrentPrincipal, accounts: Accounts) -> list[UserBody]:
    return [UserBody.of(user) for user in await accounts.users.list_users(principal)]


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
