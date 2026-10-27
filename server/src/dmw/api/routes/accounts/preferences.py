"""Each signed-in user's own view settings, the same on every device.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter

from dmw.accounts import (
    UserPreferences,
    UserPreferencesChange,
    WorkflowGraphDensity,
    WorkflowGraphLayout,
)
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.routes.accounts.requests import RequestBody
from dmw.api.routes.accounts.responses import ResponseBody

preferences_router = APIRouter(prefix="/accounts/users/me/preferences", tags=["accounts"])


class UserPreferencesBody(ResponseBody):
    workflow_graph_density: WorkflowGraphDensity
    workflow_graph_layout: WorkflowGraphLayout

    @classmethod
    def of(cls, preferences: UserPreferences) -> "UserPreferencesBody":
        return cls(
            workflow_graph_density=preferences.workflow_graph_density,
            workflow_graph_layout=preferences.workflow_graph_layout,
        )


class UserPreferencesChangeBody(RequestBody):
    """The settings to change; a setting left out stays as it is."""

    workflow_graph_density: WorkflowGraphDensity | None = None
    workflow_graph_layout: WorkflowGraphLayout | None = None


@preferences_router.get("", summary="Your view settings", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def read_preferences(principal: CurrentPrincipal, accounts: Accounts) -> UserPreferencesBody:
    return UserPreferencesBody.of(await accounts.preferences.read(principal))


@preferences_router.patch(
    "", summary="Change some of your view settings", responses=AUTHENTICATED_ROUTE_RESPONSES
)
async def change_preferences(
    body: UserPreferencesChangeBody, principal: CurrentPrincipal, accounts: Accounts
) -> UserPreferencesBody:
    change = UserPreferencesChange(
        workflow_graph_density=body.workflow_graph_density,
        workflow_graph_layout=body.workflow_graph_layout,
    )
    return UserPreferencesBody.of(await accounts.preferences.change(principal, change))
