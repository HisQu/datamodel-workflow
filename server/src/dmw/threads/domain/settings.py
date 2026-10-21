"""What a Thread works on and how it behaves: bindings and settings (threads.md T-3).

Bindings name exact versions only; nothing floats at Thread level. Settings are the
host's: the answering policy (T-6), the route (FR-CONN-2), the permission profile, the
tools of reply turns, agent instructions and the history preamble method (T-5). Both are
frozen at the start and change only through a `settings_changed` entry.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.kernel.refs import SegmentRef, VersionRef
from dmw.threads.connector_hub.protocol.turns import AgentSetupKind, TurnRoute, TurnTools
from dmw.threads.domain.values import (
    CollectionVersionRefText,
    KeyName,
    LocalName,
    StepKey,
    ThreadsModel,
    VersionRefText,
)

MAXIMUM_STEP_ROUTES: Final = 100
MAXIMUM_FALLBACK_ROUTES: Final = 8
PREAMBLE_METHOD_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}@[1-9][0-9]{0,3}$"


class AnsweringPolicy(StrEnum):
    """When the agent answers (T-6)."""

    ADDRESSED_OR_STEP_DUE = "addressed_or_step_due"
    """A message mentions the agent, or a Workflow step is due."""
    EVERY_MESSAGE = "every_message"


class ThreadBindings(ThreadsModel):
    """The exact data versions a Thread works on (T-3, Q-49: one subject)."""

    content_version: CollectionVersionRefText
    """The project content version; it may be a change set's head."""
    corpus_version: CollectionVersionRefText | None
    subject: str | None
    """A document `VersionRef` or a `SegmentRef`, or none."""

    @model_validator(mode="after")
    def _subject_is_a_document_or_segment(self) -> Self:
        if self.subject is None:
            return self
        if "#" in self.subject:
            SegmentRef.parse(self.subject)
        else:
            VersionRef.parse(self.subject)
        return self

    @property
    def subject_document(self) -> VersionRef | None:
        if self.subject is None:
            return None
        if "#" in self.subject:
            return SegmentRef.parse(self.subject).document
        return VersionRef.parse(self.subject)


class ThreadSettings(ThreadsModel):
    """The host's settings of one Thread."""

    answering_policy: AnsweringPolicy
    route: TurnRoute | None
    """The default route; `None` until the host picks one, and then no turn can run."""
    step_routes: dict[StepKey, TurnRoute] = Field(max_length=MAXIMUM_STEP_ROUTES)
    """Routes for single step keys, overriding the default."""
    fallback_routes: tuple[TurnRoute, ...] = Field(default=(), max_length=MAXIMUM_FALLBACK_ROUTES)
    """Routes a turn may fall back to, in order, when its own route has a refused key or no
    credit left (Q-93). Empty: a turn runs on its own route or not at all."""
    permission_profile: LocalName
    """A profile name on the host's PC (connector.md CN-8)."""
    reply_tools: TurnTools
    """DMW tools, skill servers and agent skills of `reply` turns."""
    reply_item_kinds: tuple[KeyName, ...]
    """Item kinds `propose_change_set` may touch in `reply` turns."""
    agent_instructions: VersionRefText | None
    """A `prompt` version that starts every fresh agent session, or none."""
    history_preamble: Annotated[str, StringConstraints(pattern=PREAMBLE_METHOD_PATTERN)]
    """How a fresh session learns the Thread so far: `full_history@1` or `recent_entries@1`."""
    host_pays_server_keys: bool = False
    """On server keys whose provider allows it, the host's key-use grant pays for other
    participants' turns that their own grant or the pool does not cover (ADR-0023). Off:
    each participant pays for their own turns (Johannes, 2026-10-21)."""
    agent_setup: AgentSetupKind = AgentSetupKind.EXTEND
    """`dmw_only`: the host's agent runs every turn of the Thread with DMW's own folder, not
    the host's own setup (agent-profiles.md AP-6, "DMW only"). Batch items always do."""

    def route_for(self, step_key: str | None) -> TurnRoute | None:
        if step_key is not None and step_key in self.step_routes:
            return self.step_routes[step_key]
        return self.route

    def routes_for(self, step_key: str | None) -> tuple[TurnRoute, ...]:
        """Every route a turn of `step_key` may run on, in order: its own, then the
        fallbacks."""
        own = self.route_for(step_key)
        routes = [own] if own is not None else []
        routes.extend(route for route in self.fallback_routes if route not in routes)
        return tuple(routes)
