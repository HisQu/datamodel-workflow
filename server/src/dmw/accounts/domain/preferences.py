"""A user's own settings, kept with the account so they are the same on every device: how
they view things, and what becomes of the memories their agents save for them alone
(ADR-0031 D5, "a config for the user themselves under profile").

Only the user reads and changes them; nobody else sees them. Each setting has a default,
so an account without stored settings, or without a setting added later, reads as the
defaults.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class WorkflowGraphDensity(StrEnum):
    """How much a collapsed card of the Workflow graph shows (processes.md P-14)."""

    COMPACT = "compact"
    """Kind and name only."""
    STANDARD = "standard"
    """Kind, name and one key fact."""
    DETAILED = "detailed"
    """Also what the step does; every input starts expanded."""


class PersonalMemoryPolicy(StrEnum):
    """What becomes of a memory the person's agent saves in personal scope (memory.md
    MEM-2). Module C reads it for each such save."""

    KEEP = "keep"
    """Active at once, as in-turn personal memory is kept by every leading assistant."""
    CONFIRM = "confirm"
    """Proposed, until the person confirms or discards it in its memory Thread."""
    OFF = "off"
    """Their agents may not save personal memories."""


class WorkflowGraphLayout(StrEnum):
    """Which way the Workflow graph runs (frontend decision F59)."""

    HORIZONTAL = "horizontal"
    """The main line left to right, its inputs in a band above it."""
    VERTICAL = "vertical"
    """The main line top to bottom on the left, its inputs to the side: for phones and the
    split view."""


@dataclass(frozen=True, slots=True, kw_only=True)
class UserPreferences:
    workflow_graph_density: WorkflowGraphDensity = WorkflowGraphDensity.STANDARD
    personal_memory_policy: PersonalMemoryPolicy = PersonalMemoryPolicy.KEEP
    workflow_graph_layout: WorkflowGraphLayout = WorkflowGraphLayout.HORIZONTAL
    open_help_in_new_tab: bool = True
    """Whether the web app opens help in its own tab, or in place of the page (web-app.md WA-6)."""


@dataclass(frozen=True, slots=True, kw_only=True)
class UserPreferencesChange:
    """The settings to change; `None` leaves a setting as it is."""

    workflow_graph_density: WorkflowGraphDensity | None = None
    personal_memory_policy: PersonalMemoryPolicy | None = None
    workflow_graph_layout: WorkflowGraphLayout | None = None
    open_help_in_new_tab: bool | None = None
