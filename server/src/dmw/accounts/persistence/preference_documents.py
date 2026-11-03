"""How a user's own settings are stored with their account (ADR-0031 D5), and the reasoning
level entry the installation's settings share."""

from __future__ import annotations

from typing import Self

from pydantic import Field

from dmw.accounts.domain.preferences import (
    AutoSettleAfter,
    PersonalMemoryPolicy,
    PreferredReasoningLevel,
    StarredLlm,
    StarredRouteKind,
    UserPreferences,
    WorkflowGraphDensity,
    WorkflowGraphLayout,
)
from dmw.kernel.persistence.stored_documents import StoredDocument


class ReasoningLevelDocument(StoredDocument):
    """One agent's preferred reasoning level, as a person's or the installation's: a list
    entry, never a field named by the agent, whose ID may hold a dot."""

    agent_id: str
    effort_id: str

    @classmethod
    def of(cls, level: PreferredReasoningLevel) -> Self:
        return cls(agent_id=level.agent_id, effort_id=level.effort_id)


def reasoning_levels_of(
    documents: list[ReasoningLevelDocument],
) -> tuple[PreferredReasoningLevel, ...]:
    """One level per agent, its last entry's: two devices that set one agent at once may
    leave two, and its next change pulls both."""
    by_agent = {document.agent_id: document.effort_id for document in documents}
    return tuple(
        PreferredReasoningLevel(agent_id=agent_id, effort_id=effort_id)
        for agent_id, effort_id in by_agent.items()
    )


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
    auto_settle_after: AutoSettleAfter = AutoSettleAfter.OFF
    favourite_workflows: list[str] = Field(default_factory=list)
    starred_llms: list[_StarredLlmDocument] = Field(default_factory=list)
    reasoning_levels: list[ReasoningLevelDocument] = Field(default_factory=list)

    def domain(self) -> UserPreferences:
        return UserPreferences(
            workflow_graph_density=self.workflow_graph_density,
            personal_memory_policy=self.personal_memory_policy,
            workflow_graph_layout=self.workflow_graph_layout,
            open_help_in_new_tab=self.open_help_in_new_tab,
            auto_settle_after=self.auto_settle_after,
            favourite_workflows=frozenset(self.favourite_workflows),
            starred_llms=tuple(
                StarredLlm(route_kind=star.route_kind, route=star.route, model_id=star.model_id)
                for star in self.starred_llms
            ),
            reasoning_levels=reasoning_levels_of(self.reasoning_levels),
        )
