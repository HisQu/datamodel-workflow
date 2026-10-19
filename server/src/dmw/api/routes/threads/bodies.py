"""Request and response bodies of the Thread routes.

Settings, bindings, mentions and entries are module C's own models, so the HTTP shape is
the stored shape and the live-socket shape (threads.md T-17); nothing is defined twice.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from dmw.threads import (
    Capability,
    HostOfferState,
    Mention,
    OpenHostOffer,
    RouteOption,
    SearchHit,
    StepProgressState,
    StoredHostOffer,
    StructuredOutput,
    ThreadBindings,
    ThreadEntry,
    ThreadOverview,
    ThreadSettings,
    ThreadState,
    TurnKind,
    TurnRecord,
    TurnRoute,
    TurnState,
    WorkflowEventKind,
)

ClientKey = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.:-]{1,100}$")]
"""The client's idempotency key: a retry with the same key returns the first result."""
VersionRefText = Annotated[str, StringConstraints(min_length=3, max_length=200)]
Title = Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------- requests


class StartThreadBody(_Body):
    title: Title
    workflow: VersionRefText | None
    """The Workflow version to follow, or none for a free Thread."""
    bindings: ThreadBindings
    settings: ThreadSettings | None
    """None takes the defaults: the host picks a route before the agent can run."""
    client_request_id: ClientKey


class PostMessageBody(_Body):
    text: Annotated[str, StringConstraints(min_length=1)]
    mentions: list[Mention] = Field(default_factory=list)
    client_message_id: ClientKey


class RequestTurnBody(_Body):
    kind: TurnKind
    step_key: str | None = None
    step: VersionRefText | None = None
    """A step version run ad hoc, instead of a step key of the Workflow."""
    input_entries: dict[str, int] = Field(default_factory=dict)
    client_request_id: ClientKey


class HumanInputBody(_Body):
    answers_entry: int
    comment: str | None = None
    choice: str | None = None
    result: StructuredOutput | None = None
    client_request_id: ClientKey


class ChangeSettingsBody(_Body):
    expected_last_entry_number: int
    settings: ThreadSettings
    bindings: ThreadBindings


class WorkflowActionBody(_Body):
    event: Literal[
        WorkflowEventKind.SKIPPED,
        WorkflowEventKind.LEFT,
        WorkflowEventKind.RESUMED,
        WorkflowEventKind.STARTED,
    ]
    step_key: str | None = None
    workflow: VersionRefText | None = None
    expected_last_entry_number: int


class AttachBody(_Body):
    connector_id: str


class ForkBody(_Body):
    at_entry: int
    title: Title
    bindings: ThreadBindings | None = None
    workflow: VersionRefText | None = None
    continue_with_step: str | None = None
    client_request_id: ClientKey


class HostOfferRequestBody(_Body):
    to_user: str


class AcceptHostOfferBody(_Body):
    connector_id: str
    expected_last_entry_number: int


class ForkOfferRequestBody(_Body):
    to_user: str
    at_entry: int


class AcceptForkOfferBody(_Body):
    title: Title
    client_request_id: ClientKey


# ---------------------------------------------------------------- responses


class OpenTurnBody(_Body):
    turn_id: str
    state: TurnState | None
    turn_kind: TurnKind
    step_key: str | None
    request_entry: int


class ThreadBody(_Body):
    thread_id: str
    project_id: str
    title: str
    parent: str | None
    """The fork point `<thread id>#<number>`."""
    first_own_number: int
    state: ThreadState
    host: str
    attached_connector: str | None
    connector_online: bool
    workflow: str | None
    workflow_active: bool
    workflow_completed: bool
    workflow_progress: dict[str, StepProgressState]
    settings: ThreadSettings
    bindings: ThreadBindings
    last_entry_number: int
    open_turn: OpenTurnBody | None
    open_human_step_entry: int | None
    agent_mention: str
    """Text in a message that addresses the agent (T-6), compared ignoring case."""

    @classmethod
    def of(cls, overview: ThreadOverview) -> Self:
        loaded = overview.loaded
        view = loaded.view
        open_turn = view.open_turn
        return cls(
            thread_id=str(loaded.thread.thread_id),
            project_id=str(loaded.thread.project_id),
            title=view.title,
            parent=str(loaded.thread.parent) if loaded.thread.parent is not None else None,
            first_own_number=loaded.thread.first_own_number,
            state=view.state,
            host=view.host,
            attached_connector=view.attached_connector,
            connector_online=overview.connector_online,
            workflow=view.workflow,
            workflow_active=view.workflow_active,
            workflow_completed=view.workflow_completed,
            workflow_progress={key: p.state for key, p in view.step_progress.items()},
            settings=view.settings,
            bindings=view.bindings,
            last_entry_number=view.last_number,
            open_turn=(
                OpenTurnBody(
                    turn_id=open_turn.turn_id,
                    state=overview.open_turn.state if overview.open_turn is not None else None,
                    turn_kind=open_turn.turn_kind,
                    step_key=open_turn.step_key,
                    request_entry=open_turn.request_entry,
                )
                if open_turn is not None
                else None
            ),
            open_human_step_entry=(
                view.open_human_step.request_entry if view.open_human_step is not None else None
            ),
            agent_mention=overview.agent_mention,
        )


class EntriesPageBody(_Body):
    thread_id: str
    entries: list[ThreadEntry]
    last_entry_number: int
    """The path's last number now; page on with `after` = the last entry received."""


class TurnBody(_Body):
    turn_id: str
    thread_id: str
    state: TurnState
    attempt: int
    request_entry: int
    finished_entry: int | None

    @classmethod
    def of(cls, turn: TurnRecord) -> Self:
        return cls(
            turn_id=str(turn.turn_id),
            thread_id=str(turn.thread_id),
            state=turn.state,
            attempt=turn.attempt,
            request_entry=turn.request_entry,
            finished_entry=turn.finished_entry,
        )


class HostOfferBody(_Body):
    offer_id: str
    thread_id: str
    from_user: str
    to_user: str
    state: HostOfferState
    expires_at: datetime

    @classmethod
    def of(cls, offer: StoredHostOffer, now: datetime) -> Self:
        return cls(
            offer_id=str(offer.offer_id),
            thread_id=str(offer.thread_id),
            from_user=str(offer.from_user),
            to_user=str(offer.to_user),
            state=offer.observed_state(now),
            expires_at=offer.expires_at,
        )


class IncomingHostOfferBody(HostOfferBody):
    """An offer of the host role made to the signed-in user, with what it is about."""

    project_id: str
    thread_title: str
    from_display_name: str

    @classmethod
    def of_open(cls, open_offer: OpenHostOffer, from_display_name: str, now: datetime) -> Self:
        return cls(
            **HostOfferBody.of(open_offer.offer, now).model_dump(),
            project_id=str(open_offer.thread.project_id),
            thread_title=open_offer.thread.title,
            from_display_name=from_display_name,
        )


class CapabilityGapBody(_Body):
    capability: str
    """`text`, `reasoning`, `tools`, `skills`, `image_input` or `minimum_context_tokens`."""
    known: Literal[Capability.NO, Capability.UNKNOWN]


class TurnFitBody(_Body):
    step_key: str | None
    """`None` stands for `reply` turns."""
    gaps: list[CapabilityGapBody]


class ModelCapabilitiesBody(_Body):
    """What the capability manifest says about a route (connector.md CN-4)."""

    text: Capability
    reasoning: Capability
    tools: Capability
    skills: Capability
    image_input: Capability
    context_tokens: int | None


class RouteOptionBody(_Body):
    """One route a connector offers, as a Thread's default route (Q-63)."""

    route: TurnRoute
    available: bool
    """The agent or API route is ready and offers the model."""
    unavailable_reason: str | None
    capabilities: ModelCapabilitiesBody
    fits: list[TurnFitBody]
    """Each turn the default route would run, with the capabilities it lacks or may lack."""
    runs_every_turn: bool

    @classmethod
    def of(cls, option: RouteOption) -> Self:
        known = option.capabilities
        return cls(
            route=option.route,
            available=known.available,
            unavailable_reason=known.unavailable_reason,
            capabilities=ModelCapabilitiesBody(
                text=known.text,
                reasoning=known.reasoning,
                tools=known.tools,
                skills=known.skills,
                image_input=known.image_input,
                context_tokens=known.context_tokens,
            ),
            fits=[
                TurnFitBody(
                    step_key=fit.step_key,
                    gaps=[
                        CapabilityGapBody(capability=gap.capability, known=gap.known)
                        for gap in fit.gaps
                    ],
                )
                for fit in option.fits
            ],
            runs_every_turn=option.runs_every_turn,
        )


class SearchHitBody(_Body):
    entry: str | None
    """`<thread id>#<number>`, or none when the Thread's title matched."""
    thread_id: str
    thread_title: str
    author_user_id: str | None
    at: str
    snippet: str

    @classmethod
    def of(cls, hit: SearchHit) -> Self:
        return cls(
            entry=str(hit.entry) if hit.entry is not None else None,
            thread_id=str(hit.thread_id),
            thread_title=hit.thread_title,
            author_user_id=hit.author_user_id,
            at=hit.at,
            snippet=hit.snippet,
        )
