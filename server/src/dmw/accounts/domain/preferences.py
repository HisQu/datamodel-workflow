"""A user's own settings, kept with the account so they are the same on every device: how
they view things, and what becomes of the memories their agents save for them alone
(ADR-0031 D5, "a config for the user themselves under profile").

Only the user reads and changes them; nobody else sees them. Each setting has a default,
so an account without stored settings, or without a setting added later, reads as the
defaults.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from dmw.kernel.ids import ItemId


class WorkflowGraphDensity(StrEnum):
    """How much a collapsed card of the Workflow graph shows (processes.md P-14)."""

    COMPACT = "compact"
    """Kind and name only."""
    STANDARD = "standard"
    """Kind, name and one key fact."""
    DETAILED = "detailed"
    """Also what the step does; every input starts expanded."""


class PersonalMemoryPolicy(StrEnum):
    """What becomes of a memory the person's agent saves for them (memory.md MEM-2); every
    memory is its owner's alone (J-01 (a)). Module C reads it for each save."""

    KEEP = "keep"
    """Active at once, as in-turn personal memory is kept by every leading assistant."""
    CONFIRM = "confirm"
    """Proposed, until the person confirms or discards it in its memory Thread."""
    OFF = "off"
    """Their agents may not save memories."""


class WorkflowGraphLayout(StrEnum):
    """Which way the Workflow graph runs (frontend decision F59)."""

    HORIZONTAL = "horizontal"
    """The main line left to right, its inputs in a band above it."""
    VERTICAL = "vertical"
    """The main line top to bottom on the left, its inputs to the side: for phones and the
    split view."""


class RunsOrder(StrEnum):
    """How the person's Runs list orders its Active, Working and Shared Runs, and which time each
    row shows (T3 Code's "Sort threads"). Johannes, 30 Nov 13:33: "by default sorted by when a
    Run's first message was sent, not resorted by the last comment; last activity is a sorting
    option and a personal preference"."""

    STARTED = "started"
    """Newest start first."""
    LAST_ACTIVITY = "last_activity"
    """By the last turn or what a person last wrote; never by notices nobody made."""


class AutoSettleAfter(StrEnum):
    """After how long without activity a Thread settles itself in the person's own list (F69,
    T3 Code's "Auto-settle inactive threads"). Fixed choices, so no half-typed number ever
    applies (T3 Code issue 24041)."""

    OFF = "off"
    ONE_DAY = "one_day"
    THREE_DAYS = "three_days"
    ONE_WEEK = "one_week"
    ONE_MONTH = "one_month"

    @property
    def inactive_for(self) -> timedelta | None:
        """`None` when the person settles their Threads only by hand."""
        return _INACTIVE_FOR.get(self)


# PRV-150: whether ending is what Settle should do to a waiting Run is the owner's to confirm.
class SettleWaiting(StrEnum):
    """What Settle does to a Run that waits for its host's input (Johannes, 1 Dec 13:07: "settle
    input threads and autoamtically have it just settled by rejecting without giving areason";
    15 Dec: "can't i have some setting to autodecline them?"). Ending closes the Run, which
    decides nothing about its content and Reopen undoes (the orchestrator, 15 Dec)."""

    END = "end"
    KEEP_WAITING = "keep_waiting"


class ReadingWidth(StrEnum):
    """How wide the Run page and a reading round's document read (Johannes, 18 Dec 15:54: "the
    viewports width default is still a personal preference to be chosen"). Fixed choices; the
    web app maps each to a width."""

    STANDARD = "standard"
    """Each page's own width, as before the setting."""
    WIDE = "wide"
    FULL = "full"
    """The whole width beside the sidebars."""


_INACTIVE_FOR: Final = {
    AutoSettleAfter.ONE_DAY: timedelta(days=1),
    AutoSettleAfter.THREE_DAYS: timedelta(days=3),
    AutoSettleAfter.ONE_WEEK: timedelta(days=7),
    AutoSettleAfter.ONE_MONTH: timedelta(days=30),
}


class StarredRouteKind(StrEnum):
    AGENT = "agent"
    API_KEY = "api_key"


@dataclass(frozen=True, slots=True, kw_only=True)
class StarredLlm:
    """An LLM the person starred in the LLM picker (F106): by its route, an agent or a
    provider, never by PC, so the star follows them to every PC with the same agent or
    provider (T3 Code keys favourites by provider instance and model)."""

    route_kind: StarredRouteKind
    route: str
    """The agent's ID, such as `codex`; for an API key, the provider's host."""
    model_id: str


AGENT_ID_PATTERN: Final = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"
"""An agent's ID as the PCs report it: the connector protocol's `LocalName`, which module A
cannot import."""


@dataclass(frozen=True, slots=True, kw_only=True)
class PreferredReasoningLevel:
    """The reasoning level an agent's turns run with when the Run leaves it at "Standard"
    (Johannes, 3 Nov 16:51): by the agent's ID and one of the levels its PCs report, never a
    list in code. Module C applies it only where the agent offers it."""

    agent_id: str
    effort_id: str


@dataclass(frozen=True, slots=True, kw_only=True)
class UserPreferences:
    workflow_graph_density: WorkflowGraphDensity = WorkflowGraphDensity.STANDARD
    personal_memory_policy: PersonalMemoryPolicy = PersonalMemoryPolicy.OFF
    workflow_graph_layout: WorkflowGraphLayout = WorkflowGraphLayout.HORIZONTAL
    open_help_in_new_tab: bool = True
    """Whether the web app opens help in its own tab, or in place of the page (web-app.md WA-6)."""
    open_content_in_new_tab: bool = True
    """Whether content links open a new tab or replace the page (Johannes, 5 Nov 17:51)."""
    closing_returns_to_last_tab: bool = True
    """Whether closing the tab worked in shows the one before it, or a neighbour (#263)."""
    runs_order: RunsOrder = RunsOrder.STARTED
    auto_settle_after: AutoSettleAfter = AutoSettleAfter.OFF
    """Off until the person chooses: nobody's list changes by itself on update."""
    settle_waiting: SettleWaiting = SettleWaiting.END
    reading_width: ReadingWidth = ReadingWidth.STANDARD
    favourite_workflows: frozenset[str] = frozenset()
    """The Workflows the person starred, by item ID, so each newer version stays starred (F97)."""
    starred_llms: tuple[StarredLlm, ...] = ()
    """In the order starred."""
    reasoning_levels: tuple[PreferredReasoningLevel, ...] = ()
    """The person's own level per agent, over the installation's; one per agent."""


@dataclass(frozen=True, slots=True)
class FavouriteWorkflowChange:
    """Star or unstar one Workflow: one item per change, so two devices never undo each
    other's stars."""

    workflow: ItemId
    favourite: bool


@dataclass(frozen=True, slots=True)
class StarredLlmChange:
    """Star or unstar one LLM: one per change, so two devices never undo each other's stars
    (BA16-04); a new star goes after the others."""

    llm: StarredLlm
    starred: bool


@dataclass(frozen=True, slots=True)
class ReasoningLevelChange:
    """Set one agent's level, or with `effort_id` `None` go back to the installation's: one
    agent per change, so two devices never undo each other's levels."""

    agent_id: str
    effort_id: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class UserPreferencesChange:
    """The settings to change; `None` leaves a setting as it is."""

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
    favourite_workflow: FavouriteWorkflowChange | None = None
    starred_llm: StarredLlmChange | None = None
    reasoning_level: ReasoningLevelChange | None = None
