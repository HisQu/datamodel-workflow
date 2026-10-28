"""Each signed-in user's own settings, the same on every device: view settings, and what
becomes of the memories their agents save for them alone (ADR-0031 D5).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from fastapi import APIRouter
from pydantic import Field

from dmw.accounts import (
    AutoSettleAfter,
    PersonalMemoryPolicy,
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
    personal_memory_policy: PersonalMemoryPolicy = Field(
        description="What becomes of a memory your agents save for you alone: kept at once, "
        "waiting for your confirmation in its memory Thread, or not saved."
    )
    workflow_graph_layout: WorkflowGraphLayout
    open_help_in_new_tab: bool
    auto_settle_after: AutoSettleAfter = Field(
        description="After how long without activity a Thread settles itself in your list."
    )

    @classmethod
    def of(cls, preferences: UserPreferences) -> "UserPreferencesBody":
        return cls(
            workflow_graph_density=preferences.workflow_graph_density,
            personal_memory_policy=preferences.personal_memory_policy,
            workflow_graph_layout=preferences.workflow_graph_layout,
            open_help_in_new_tab=preferences.open_help_in_new_tab,
            auto_settle_after=preferences.auto_settle_after,
        )


class UserPreferencesChangeBody(RequestBody):
    """The settings to change; a setting left out stays as it is."""

    workflow_graph_density: WorkflowGraphDensity | None = None
    personal_memory_policy: PersonalMemoryPolicy | None = None
    workflow_graph_layout: WorkflowGraphLayout | None = None
    open_help_in_new_tab: bool | None = None
    auto_settle_after: AutoSettleAfter | None = None


@preferences_router.get("", summary="Your own settings", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def read_preferences(principal: CurrentPrincipal, accounts: Accounts) -> UserPreferencesBody:
    return UserPreferencesBody.of(await accounts.preferences.read(principal))


@preferences_router.patch(
    "", summary="Change some of your own settings", responses=AUTHENTICATED_ROUTE_RESPONSES
)
async def change_preferences(
    body: UserPreferencesChangeBody, principal: CurrentPrincipal, accounts: Accounts
) -> UserPreferencesBody:
    change = UserPreferencesChange(
        workflow_graph_density=body.workflow_graph_density,
        personal_memory_policy=body.personal_memory_policy,
        workflow_graph_layout=body.workflow_graph_layout,
        open_help_in_new_tab=body.open_help_in_new_tab,
        auto_settle_after=body.auto_settle_after,
    )
    return UserPreferencesBody.of(await accounts.preferences.change(principal, change))
