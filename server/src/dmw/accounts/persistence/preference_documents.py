"""How a user's own settings are stored with their account (ADR-0031 D5)."""

from __future__ import annotations

import re

from pydantic import Field

from dmw.accounts.domain.preferences import (
    AGENT_ID_PATTERN,
    AutoSettleAfter,
    PersonalMemoryPolicy,
    PreferredReasoningLevel,
    ReadingWidth,
    RunsOrder,
    SettleWaiting,
    StarredLlm,
    StarredRouteKind,
    UserPreferences,
    WorkflowGraphDensity,
    WorkflowGraphLayout,
)
from dmw.kernel.persistence.stored_documents import StoredDocument


def reasoning_level_field(agent_id: str) -> str:
    """Where one agent's level is stored, so one update sets or clears it alone: under the
    agent's ID with each dot as `~`, since MongoDB reads a dot in an update as a path. An
    agent ID holds no `~` and never starts with `$`."""
    if re.fullmatch(AGENT_ID_PATTERN, agent_id) is None:
        message = f"Not an agent ID: {agent_id!r}"
        raise ValueError(message)
    return "preferences.reasoning_levels." + agent_id.replace(".", "~")


class _StarredLlmDocument(StoredDocument):
    route_kind: StarredRouteKind
    route: str
    model_id: str


class PreferencesDocument(StoredDocument):
    """The user's own view settings; each one added later reads as its default."""

    workflow_graph_density: WorkflowGraphDensity = WorkflowGraphDensity.STANDARD
    personal_memory_policy: PersonalMemoryPolicy = PersonalMemoryPolicy.OFF
    workflow_graph_layout: WorkflowGraphLayout = WorkflowGraphLayout.HORIZONTAL
    open_help_in_new_tab: bool = True
    open_content_in_new_tab: bool = True
    closing_returns_to_last_tab: bool = Field(default=True, exclude_if=lambda returns: returns)
    """Stored only once a person chooses another, as `reasoning_levels`."""
    runs_order: RunsOrder = Field(
        default=RunsOrder.STARTED, exclude_if=lambda order: order is RunsOrder.STARTED
    )
    """Stored only once a person chooses another, as `reasoning_levels`."""
    auto_settle_after: AutoSettleAfter = AutoSettleAfter.OFF
    settle_waiting: SettleWaiting = Field(
        default=SettleWaiting.END, exclude_if=lambda choice: choice is SettleWaiting.END
    )
    """Stored only once a person chooses another, as `reasoning_levels`."""
    reading_width: ReadingWidth = Field(
        default=ReadingWidth.STANDARD, exclude_if=lambda width: width is ReadingWidth.STANDARD
    )
    """Stored only once a person chooses another, as `reasoning_levels`."""
    favourite_workflows: list[str] = Field(default_factory=list)
    starred_llms: list[_StarredLlmDocument] = Field(default_factory=list)
    reasoning_levels: dict[str, str] = Field(
        default_factory=dict, exclude_if=lambda levels: not levels
    )
    """Level by agent, under `reasoning_level_field`'s key. Stored only once a person sets one,
    so a new account's record stays readable by a server from before the setting (rollback)."""

    def domain(self) -> UserPreferences:
        levels = {key.replace("~", "."): effort for key, effort in self.reasoning_levels.items()}
        return UserPreferences(
            workflow_graph_density=self.workflow_graph_density,
            personal_memory_policy=self.personal_memory_policy,
            workflow_graph_layout=self.workflow_graph_layout,
            open_help_in_new_tab=self.open_help_in_new_tab,
            open_content_in_new_tab=self.open_content_in_new_tab,
            closing_returns_to_last_tab=self.closing_returns_to_last_tab,
            runs_order=self.runs_order,
            auto_settle_after=self.auto_settle_after,
            settle_waiting=self.settle_waiting,
            reading_width=self.reading_width,
            favourite_workflows=frozenset(self.favourite_workflows),
            starred_llms=tuple(
                StarredLlm(route_kind=star.route_kind, route=star.route, model_id=star.model_id)
                for star in self.starred_llms
            ),
            reasoning_levels=tuple(
                PreferredReasoningLevel(agent_id=agent_id, effort_id=effort_id)
                for agent_id, effort_id in sorted(levels.items())
            ),
        )
