"""Each signed-in user's own settings, the same on every device: view settings, and what
becomes of the memories their agents save for them alone (ADR-0031 D5).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated

from fastapi import APIRouter
from pydantic import Field, StringConstraints

from dmw.accounts import (
    AGENT_ID_PATTERN,
    AutoSettleAfter,
    FavouriteWorkflowChange,
    PersonalMemoryPolicy,
    PreferredReasoningLevel,
    ReadingWidth,
    ReasoningLevelChange,
    RunsOrder,
    SettleWaiting,
    StarredLlm,
    StarredLlmChange,
    StarredRouteKind,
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
from dmw.kernel.ids import ItemId

preferences_router = APIRouter(prefix="/accounts/users/me/preferences", tags=["accounts"])


_RouteText = Annotated[str, StringConstraints(min_length=1, max_length=253)]
_AgentId = Annotated[str, StringConstraints(pattern=AGENT_ID_PATTERN)]
_LevelText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class StarredLlmBody(RequestBody):
    route_kind: StarredRouteKind
    route: _RouteText = Field(
        description="The agent's ID, or for an API key the provider's host: never a PC."
    )
    model_id: Annotated[str, StringConstraints(min_length=1, max_length=200)]

    @classmethod
    def of(cls, star: StarredLlm) -> "StarredLlmBody":
        return cls(route_kind=star.route_kind, route=star.route, model_id=star.model_id)

    def domain(self) -> StarredLlm:
        return StarredLlm(route_kind=self.route_kind, route=self.route, model_id=self.model_id)


class ReasoningLevelBody(RequestBody):
    agent_id: _AgentId = Field(description="The agent's ID, as its PCs report it.")
    effort_id: _LevelText = Field(description="One of the levels the agent reports.")

    @classmethod
    def of(cls, level: PreferredReasoningLevel) -> "ReasoningLevelBody":
        return cls(agent_id=level.agent_id, effort_id=level.effort_id)

    def domain(self) -> PreferredReasoningLevel:
        return PreferredReasoningLevel(agent_id=self.agent_id, effort_id=self.effort_id)


class UserPreferencesBody(ResponseBody):
    workflow_graph_density: WorkflowGraphDensity
    personal_memory_policy: PersonalMemoryPolicy = Field(
        description="What becomes of a memory your agents save for you alone: kept at once, "
        "waiting for your confirmation in its memory Thread, or not saved."
    )
    workflow_graph_layout: WorkflowGraphLayout
    open_help_in_new_tab: bool
    open_content_in_new_tab: bool
    closing_returns_to_last_tab: bool = Field(
        description="Whether closing a tab shows the tab you worked in before it, or a neighbour."
    )
    runs_order: RunsOrder = Field(
        description="How your Runs list orders your Runs, and which time each row shows."
    )
    auto_settle_after: AutoSettleAfter = Field(
        description="After how long without activity a Thread settles itself in your list."
    )
    settle_waiting: SettleWaiting = Field(
        description="What Settle does to a Run you host that waits for your input: end it or not."
    )
    reading_width: ReadingWidth = Field(
        description="How wide the Run page and a reading round's document read."
    )
    favourite_workflows: list[str] = Field(
        description="The Workflows you starred, by item ID: every version of each (F97)."
    )
    starred_llms: list[StarredLlmBody] = Field(
        description="The LLMs you starred in the LLM picker, in the order starred (F106)."
    )
    reasoning_levels: list[ReasoningLevelBody] = Field(
        description="Your reasoning level per agent, for Runs left at Standard; one per agent."
    )
    installation_reasoning_levels: list[ReasoningLevelBody] = Field(
        description="The installation's level per agent, read-only here: Standard's level for "
        "an agent you set none for."
    )

    @classmethod
    def of(
        cls,
        preferences: UserPreferences,
        installation_reasoning_levels: tuple[PreferredReasoningLevel, ...],
    ) -> "UserPreferencesBody":
        return cls(
            workflow_graph_density=preferences.workflow_graph_density,
            personal_memory_policy=preferences.personal_memory_policy,
            workflow_graph_layout=preferences.workflow_graph_layout,
            open_help_in_new_tab=preferences.open_help_in_new_tab,
            open_content_in_new_tab=preferences.open_content_in_new_tab,
            closing_returns_to_last_tab=preferences.closing_returns_to_last_tab,
            runs_order=preferences.runs_order,
            auto_settle_after=preferences.auto_settle_after,
            settle_waiting=preferences.settle_waiting,
            reading_width=preferences.reading_width,
            favourite_workflows=sorted(preferences.favourite_workflows),
            starred_llms=[StarredLlmBody.of(star) for star in preferences.starred_llms],
            reasoning_levels=[
                ReasoningLevelBody.of(level) for level in preferences.reasoning_levels
            ],
            installation_reasoning_levels=[
                ReasoningLevelBody.of(level) for level in installation_reasoning_levels
            ],
        )


class FavouriteWorkflowChangeBody(RequestBody):
    workflow: str = Field(description="The Workflow's item ID.")
    favourite: bool = Field(description="`true` stars it, `false` unstars it.")


class StarredLlmChangeBody(RequestBody):
    llm: StarredLlmBody
    starred: bool = Field(description="`true` stars it, after the others; `false` unstars it.")


class ReasoningLevelChangeBody(RequestBody):
    agent_id: _AgentId = Field(description="The agent's ID, as its PCs report it.")
    effort_id: _LevelText | None = Field(
        description="One of the levels the agent reports; `null` goes back to the installation's."
    )


class UserPreferencesChangeBody(RequestBody):
    """The settings to change; a setting left out stays as it is."""

    workflow_graph_density: WorkflowGraphDensity | None = None
    personal_memory_policy: PersonalMemoryPolicy | None = None
    workflow_graph_layout: WorkflowGraphLayout | None = None
    open_help_in_new_tab: bool | None = None
    open_content_in_new_tab: bool | None = None
    closing_returns_to_last_tab: bool | None = None
    runs_order: RunsOrder | None = None
    auto_settle_after: AutoSettleAfter | None = None
    settle_waiting: SettleWaiting | None = None
    reading_width: ReadingWidth | None = None
    favourite_workflow: FavouriteWorkflowChangeBody | None = Field(
        default=None, description="Star or unstar one Workflow; the others stay as they are."
    )
    starred_llm: StarredLlmChangeBody | None = Field(
        default=None, description="Star or unstar one LLM; the others stay as they are."
    )
    reasoning_level: ReasoningLevelChangeBody | None = Field(
        default=None, description="Set one agent's level; the others stay as they are."
    )


@preferences_router.get("", summary="Your own settings", responses=AUTHENTICATED_ROUTE_RESPONSES)
async def read_preferences(principal: CurrentPrincipal, accounts: Accounts) -> UserPreferencesBody:
    return UserPreferencesBody.of(
        await accounts.preferences.read(principal),
        await accounts.preferences.installation_reasoning_levels(),
    )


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
        open_content_in_new_tab=body.open_content_in_new_tab,
        closing_returns_to_last_tab=body.closing_returns_to_last_tab,
        runs_order=body.runs_order,
        auto_settle_after=body.auto_settle_after,
        settle_waiting=body.settle_waiting,
        reading_width=body.reading_width,
        favourite_workflow=(
            None
            if body.favourite_workflow is None
            else FavouriteWorkflowChange(
                workflow=ItemId.parse(body.favourite_workflow.workflow),
                favourite=body.favourite_workflow.favourite,
            )
        ),
        starred_llm=None
        if body.starred_llm is None
        else StarredLlmChange(body.starred_llm.llm.domain(), body.starred_llm.starred),
        reasoning_level=None
        if body.reasoning_level is None
        else ReasoningLevelChange(body.reasoning_level.agent_id, body.reasoning_level.effort_id),
    )
    return UserPreferencesBody.of(
        await accounts.preferences.change(principal, change),
        await accounts.preferences.installation_reasoning_levels(),
    )
