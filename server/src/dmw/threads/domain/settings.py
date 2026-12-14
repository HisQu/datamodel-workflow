"""What a Thread works on and how it behaves: bindings and settings (threads.md T-3).

Bindings name exact versions only; nothing floats at Thread level. Settings are the
host's: the route (FR-CONN-2), the permission profile, the tools of reply turns, agent
instructions and the history preamble method (T-5). Both are frozen at the start and change
only through a `settings_changed` entry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Final, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.kernel.reference_texts import ThreadEntryRefText
from dmw.kernel.refs import SegmentRef, VersionRef
from dmw.threads.domain.values import (
    CollectionVersionRefText,
    KeyName,
    LocalName,
    StepKey,
    ThreadsModel,
    VersionRefText,
)
from dmw.threads.protocol.turns import AgentSetupKind, PermissionModeKind, TurnRoute, TurnTools

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import SegmentStep

MAXIMUM_STEP_ROUTES: Final = 100
MAXIMUM_FALLBACK_ROUTES: Final = 8
PREAMBLE_METHOD_PATTERN: Final = r"^[a-z][a-z0-9_]{0,62}@[1-9][0-9]{0,3}$"
_RETIRED_SETTINGS: Final = frozenset({"answering_policy", "host_pays_server_keys"})


class ThreadBindings(ThreadsModel):
    """The exact data versions a Thread works on (T-3, Q-49: one subject)."""

    content_version: CollectionVersionRefText
    """The project content version; it may be a change set's head."""
    corpus_version: CollectionVersionRefText | None
    subject: str | None
    """A document `VersionRef` or a `SegmentRef`, or none."""
    source_version: CollectionVersionRefText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """A commit of a hosted source of the project, for `source_version` tool inputs
    (processes.md P-6); a source update's Thread binds the new commit."""
    selection: tuple[str, ...] = Field(
        default=(), max_length=200, exclude_if=lambda value: not value
    )
    """Ordered, non-overlapping entries of the bound corpus (W-15)."""
    context_outputs: tuple[ThreadEntryRefText, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    """Frozen final outputs of earlier plan units; reference context only (W-15 E-4)."""

    @model_validator(mode="after")
    def _subject_is_a_document_or_segment(self) -> Self:
        if self.selection:
            if self.subject != self.selection[0]:
                message = "the subject is the first selected entry"
                raise ValueError(message)
            entries: list[tuple[VersionRef, tuple[SegmentStep, ...]]] = []
            for reference in self.selection:
                segment = SegmentRef.parse(reference) if "#" in reference else None
                document = segment.document if segment else VersionRef.parse(reference)
                path = segment.segment_path.steps if segment else ()
                for prior_document, prior_path in entries:
                    if document == prior_document and (
                        path[: len(prior_path)] == prior_path or prior_path[: len(path)] == path
                    ):
                        message = "selected entries are distinct and do not contain each other"
                        raise ValueError(message)
                entries.append((document, path))
        if self.subject is None:
            return self
        if "#" in self.subject:
            SegmentRef.parse(self.subject)
        else:
            VersionRef.parse(self.subject)
        return self

    @property
    def subject_document(self) -> VersionRef | None:
        return bound_entry(self.subject)[0] if self.subject is not None else None

    @property
    def bound_entries(self) -> tuple[tuple[VersionRef, SegmentRef | None], ...]:
        """The selection, or else the subject alone: each entry's document, and its segment
        if it is one."""
        references = self.selection or ((self.subject,) if self.subject is not None else ())
        return tuple(bound_entry(reference) for reference in references)

    @property
    def bound_documents(self) -> frozenset[VersionRef]:
        """The document versions the bound entries are in."""
        return frozenset(document for document, _ in self.bound_entries)

    def onto_documents(
        self, corpus_version: str, documents: Mapping[ItemId, VersionRef]
    ) -> ThreadBindings:
        """These bindings on another version of their corpus: each bound entry names its
        document's version in `documents`, and a segment keeps its path (D6)."""

        def moved(reference: str) -> str:
            document, segment = bound_entry(reference)
            version = documents[document.item_id]
            if segment is None:
                return str(version)
            return str(SegmentRef(document=version, segment_path=segment.segment_path))

        return ThreadBindings.model_validate(
            {
                **self.model_dump(),
                "corpus_version": corpus_version,
                "subject": moved(self.subject) if self.subject is not None else None,
                "selection": tuple(moved(reference) for reference in self.selection),
            }
        )


def bound_entry(reference: str) -> tuple[VersionRef, SegmentRef | None]:
    """A subject or selection entry: its document, and its segment if it is one."""
    if "#" in reference:
        segment = SegmentRef.parse(reference)
        return segment.document, segment
    return VersionRef.parse(reference), None


@dataclass(frozen=True, slots=True)
class StepRoute:
    """The route an agent step runs on (F106): its own choice, else the Thread's default."""

    route: TurnRoute | None
    """`None` until the host picks a default and the step has no choice of its own."""
    own: bool
    """The step's own choice (`step_routes`), not the Thread's default."""


class StartRoutes(ThreadsModel):
    """The LLM routes a start chooses (F106, TR-A2-04): the Thread's default and any agent
    step's own, set before the first agent step can run, with the Run's permission mode on
    them. The start's other settings are `ThreadStarts.default_settings()`."""

    route: TurnRoute
    step_routes: dict[StepKey, TurnRoute] = Field(
        default_factory=dict, max_length=MAXIMUM_STEP_ROUTES
    )
    permission_mode: PermissionModeKind = PermissionModeKind.AUTO_REVIEW

    def applied_to(self, settings: ThreadSettings) -> ThreadSettings:
        """`settings` with the start's routes, and its permission mode where it names one (TA-3)."""
        update: dict[str, object] = {"route": self.route, "step_routes": dict(self.step_routes)}
        if "permission_mode" in self.model_fields_set:
            update["permission_mode"] = self.permission_mode
        return settings.model_copy(update=update)


class ThreadSettings(ThreadsModel):
    """The host's settings of one Thread."""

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
    agent_setup: AgentSetupKind = AgentSetupKind.EXTEND
    """`dmw_only`: the host's agent runs every turn of the Thread with DMW's own folder, not
    the host's own setup (agent-profiles.md AP-6, "DMW only"). Batch items always do."""
    permission_mode: PermissionModeKind = Field(
        default=PermissionModeKind.AUTO_REVIEW,
        exclude_if=lambda value: value is PermissionModeKind.AUTO_REVIEW,
    )
    """What the agent may do without asking in every agent turn of the Run, within what DMW
    lets the host do on their PC (connector.md TA-3). Settings stored before it read as Auto,
    and Auto is left out when stored, so they stay as they were."""
    stop_before_agent_steps: bool = False
    """"Stop before agent steps": an agent step that would start by itself waits until a
    person runs it, so its filled inputs and prompt can be reviewed first (O4 of the workflow
    design proposal, section 0.8; built provisionally, awaiting acceptance). Tool and person
    steps start as before. A start that doesn't say takes it from its Workflow (`proven`)."""

    @model_validator(mode="before")
    @classmethod
    def _without_retired_settings(cls, data: object) -> object:
        """Settings recorded before 28 Oct 2026 may name an answering policy (every message
        is a request to the agent now: F70, FR-THREAD-7, T-6) or let the host pay for others
        on server keys (the sender pays now: MA-C4); both are read away."""
        if isinstance(data, dict) and _RETIRED_SETTINGS & data.keys():
            return {key: value for key, value in data.items() if key not in _RETIRED_SETTINGS}
        return data

    def route_for(self, step_key: str | None) -> TurnRoute | None:
        if step_key is not None and step_key in self.step_routes:
            return self.step_routes[step_key]
        return self.route

    def step_route(self, step_key: str) -> StepRoute:
        return StepRoute(route=self.route_for(step_key), own=step_key in self.step_routes)

    def every_route(self) -> tuple[TurnRoute, ...]:
        """Every route the settings name: the default, the steps' own and the fallbacks."""
        named = (self.route, *self.step_routes.values(), *self.fallback_routes)
        return tuple(route for route in named if route is not None)

    def routes_for(self, step_key: str | None) -> tuple[TurnRoute, ...]:
        """Every route a turn of `step_key` may run on, in order: its own, then the
        fallbacks."""
        own = self.route_for(step_key)
        routes = [own] if own is not None else []
        routes.extend(route for route in self.fallback_routes if route not in routes)
        return tuple(routes)
