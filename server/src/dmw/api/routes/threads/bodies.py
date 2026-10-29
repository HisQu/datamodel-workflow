"""Request and response bodies of the Thread routes.

Settings, bindings, mentions and entries are module C's own models, so the HTTP shape is
the stored shape and the live-socket shape (threads.md T-17); nothing is defined twice.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from dmw.api.routes.content.project_content.declaration_bodies import StepPlanBody
from dmw.api.routes.threads.memory_bodies import KeepMemoryBody
from dmw.api.routes.threads.open_turn_bodies import OpenTurnBody
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel import reference_texts
from dmw.kernel.refs import GitObjectId
from dmw.threads import (
    AgentSetupKind,
    AwaitingApproval,
    HostOfferState,
    ImportedExample,
    KeptInputChange,
    Mention,
    MergeAcknowledgementAnswer,
    OpenHostOffer,
    OutcomeNoticePayload,
    ReleaseAnswer,
    ReviewAnswer,
    SearchHit,
    StartRoutes,
    StepProgressState,
    StoredHostOffer,
    StructuredOutput,
    TalkRequest,
    ThreadBindings,
    ThreadEntry,
    ThreadOverview,
    ThreadSettings,
    ThreadState,
    ThreadStepPlan,
    TurnKind,
    TurnRecord,
    TurnRoute,
    TurnState,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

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
    routes: StartRoutes | None = Field(
        default=None,
        description="The LLM routes the start chose, the Thread's default and agent steps' own, "
        "over `settings` or the defaults: the first agent step runs on them (F106).",
    )
    client_request_id: ClientKey
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="Values for the Workflow's inputs, by exposed input name, or by "
        "destination (`<flat step key>.<input>`) for a step input the start asks for "
        "(ADR-0032 D7). Each step takes its own when it runs. Checked as `prepare` checks "
        "them; a missing one is not refused.",
    )


class StartPresentationBody(_Body):
    """A run of the project's presentation of one document (F84 D-07, D-15)."""

    subject: reference_texts.VersionRefText
    """The document version: its version in its corpus's latest version."""
    client_request_id: ClientKey


class StartPreparationBody(_Body):
    workflow: VersionRefText
    bindings: ThreadBindings
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="Values as a start would give them: by exposed input name, or by "
        "destination for a step input the start asks for.",
    )


class StepPlansBody(_Body):
    step_key: str | None = None
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="A run's values for `step_key`'s inputs, by name, as the step run would "
        "send them: the plans say what they would fill.",
    )


class StepRouteBody(_Body):
    route: TurnRoute | None = Field(
        description="The route the step runs on; `null` until the host picks a default."
    )
    own: bool = Field(
        description="The step's own choice (`step_routes`), not the Thread's default route."
    )


class ThreadStepPlanBody(StepPlanBody):
    runs_with: StepRouteBody | None = Field(
        default=None,
        description="The route an agent step runs with (`dmwp:runsWith`, F106), from the "
        "Thread's settings; `null` for other steps.",
    )

    @classmethod
    def of_thread(cls, planned: ThreadStepPlan) -> Self:
        runs_with = planned.runs_with
        return cls(
            **StepPlanBody.of(planned.plan).model_dump(),
            runs_with=None
            if runs_with is None
            else StepRouteBody(route=runs_with.route, own=runs_with.own),
        )


class StartQuestionBody(_Body):
    """A start not made yet (F106, TR-A2-04): the Workflow and the content version it would bind."""

    workflow: VersionRefText
    content_version: reference_texts.CollectionVersionRefText


class StartRouteOptionsBody(StartQuestionBody):
    """The route options of a start not made yet, and the LLM routes chosen so far."""

    connector_id: str | None = Field(
        default=None,
        description="The PC whose routes are listed; none: no routes, only whether the start "
        "needs an LLM at all (`needs_route`).",
    )
    step_key: str | None = Field(
        default=None, description="An agent step's own route, matched with its requirements alone."
    )
    routes: StartRoutes | None = Field(
        default=None,
        description="The routes chosen so far: steps with their own route leave the default's fit.",
    )


class PostMessageBody(_Body):
    text: Annotated[str, StringConstraints(min_length=1)]
    mentions: list[Mention] = Field(
        default_factory=list,
        description=(
            "Entries `<thread id>#<number>` the message refers to (T-13), and tool versions"
            " given to the agent (W2-6)."
        ),
    )
    client_message_id: ClientKey


class RequestTurnBody(_Body):
    kind: TurnKind
    step_key: str | None = None
    step: VersionRefText | None = None
    """A step version run ad hoc, instead of a step key of the Workflow."""
    tool: VersionRefText | None = None
    """A tool version run without a step (kind `step`, no step key or step): its inputs come
    from `input_values`, its parameters from `parameters` (W2-6)."""
    parameters: dict[str, JsonValue] = Field(default_factory=dict)
    """The parameters of a `tool` run, by name; a missing one takes its default."""
    input_entries: dict[str, int] = Field(default_factory=dict)
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="Values for the step's declared inputs, by input name (ADR-0032 D7): "
        "each fills the input slot a placeholder reads, instead of an entry's output. For a "
        "`tool` run, the tool's inputs.",
    )
    client_request_id: ClientKey
    agent_setup: AgentSetupKind = AgentSetupKind.EXTEND
    """`dmw_only`: run this turn without the host's own agent setup ("Try with DMW only",
    agent-profiles.md AP-6)."""


class TalkBody(_Body):
    """A talk with the agent of a waiting review (F105): the person's edited result and
    their request, sent to that agent's own session."""

    review_entry: int
    """The waiting review step's request."""
    request: str
    result: StructuredOutput | None = None
    """The edited result as the review form holds it; `None` when nothing was changed."""
    client_request_id: ClientKey

    def talk(self) -> TalkRequest:
        return TalkRequest(
            review_entry=self.review_entry, request=self.request, reviewed=self.result
        )


class ReviewAnswerBody(_Body):
    """A curator's answer to a `review_change_set` step (ADR-0026-D2)."""

    decision: ReviewDecisionKind
    reviewed_head: str
    """The head the curator saw; anything newer is stale."""
    acknowledgement: MergeAcknowledgementAnswer | None = None
    """For a merge: required when checks fail, did not run, or conflicts were found (R-3)."""
    release: ReleaseAnswer | None = None
    """For a merge: a changelog line and how big the change is."""

    def answer(self, comment: str | None) -> ReviewAnswer:
        return ReviewAnswer(
            decision=self.decision,
            reviewed_head=GitObjectId.parse(self.reviewed_head),
            comment=comment or "",
            acknowledgement=self.acknowledgement,
            release=self.release,
        )


class HumanInputBody(_Body):
    answers_entry: int
    comment: str | None = None
    choice: str | None = None
    result: StructuredOutput | None = None
    workspace_file: str | None = None
    """For a `workspace_file` response: the file's path in the host's workspace, with `/`.
    The server records it as the step's `result`."""
    review: ReviewAnswerBody | None = None
    """For a `review_change_set` response: the curator's decision; `comment` is its reason."""
    memory: KeepMemoryBody | None = None
    """For a `keep_memory` response: the memory kept, through the memories service; the
    server records its ID as the step's `result` (ADR-0031 D5). A `review_memory` response
    is answered with `choice` `confirm` or `discard`."""
    client_request_id: ClientKey


class ChangeSettingsBody(_Body):
    expected_last_entry_number: int
    settings: ThreadSettings
    bindings: ThreadBindings


class RenameBody(_Body):
    expected_last_entry_number: int
    title: Title


class AttachBody(_Body):
    connector_id: str
    settings: ThreadSettings | None = Field(
        default=None,
        description="The settings the host chose for it, written before it goes live there.",
    )
    expected_last_entry_number: int | None = Field(
        default=None, description="With `settings`: the last entry the host saw."
    )


class HostOfferRequestBody(_Body):
    to_user: str


class AcceptHostOfferBody(_Body):
    connector_id: str
    expected_last_entry_number: int


class HostRequestBody(_Body):
    """Ask for the host role (F55): the online connector of yours the Thread would run on, and
    the settings it would run with once approved (left out: as they are)."""

    connector_id: str
    settings: ThreadSettings | None = None


class ApproveHostRequestBody(_Body):
    expected_last_entry_number: int


class ForkOfferRequestBody(_Body):
    to_user: str
    at_entry: int


class AcceptForkOfferBody(_Body):
    title: Title
    client_request_id: ClientKey


# ---------------------------------------------------------------- responses


class DepartureBody(_Body):
    """A switch away from a Workflow (F126), as its entry recorded it."""

    workflow: str = Field(description="The Workflow version left.")
    after_step: str | None = Field(
        description="Its furthest step that was done or skipped; `null` when none was."
    )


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
    departures: list[DepartureBody] = Field(default_factory=list)
    """Each switch away from a Workflow, in order (F126): what the Thread followed before,
    which also names the steps of its earlier entries."""
    workflow_active: bool
    workflow_completed: bool
    workflow_progress: dict[str, StepProgressState]
    workflow_run_to: str | None = None
    """The step the host runs the Workflow to (F100), until it is done or skipped."""
    workflow_run_skips: dict[str, list[str]] = Field(default_factory=dict)
    """For each step, the steps on request a run to it skips (PC-4)."""
    settings: ThreadSettings
    bindings: ThreadBindings
    last_entry_number: int
    open_turn: OpenTurnBody | None
    awaiting_approvals: list[AwaitingApproval] = Field(default_factory=list)
    """Every open turn that waits for its tool's approval, with the request the host may
    answer here (connector.md TA-6)."""
    open_human_step_entry: int | None
    serves_participants: bool
    """The attached connector also runs other participants' turns (a server host on
    administrator-held keys, ADR-0023); a PC's connector runs only its host's (R2)."""
    waiting_for_sender: list[int]
    """Messages, by entry number, that wait until their sender holds the Thread and runs
    them on their own agent (T-6, R2)."""
    imported_example: ImportedExample | None = None
    """Set when the Thread is a saved example run imported from a recording: when and with
    which agent and connector it ran. Its turns did not run on this server."""
    kept_input_changes: list[KeptInputChange] = Field(default_factory=list)
    """Steps the Thread kept at its fork that read an item which has a newer version now,
    until they run again: a quiet note on the kept result."""
    latest_outcome: OutcomeNoticePayload | None = None
    """What became of the latest change set the Thread proposed or reviews: sent back,
    scrapped or merged (ADR-0026-D4)."""

    @classmethod
    def of(cls, overview: ThreadOverview) -> Self:
        loaded = overview.loaded
        view = loaded.view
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
            departures=[
                DepartureBody(workflow=item.workflow, after_step=item.after_step)
                for item in view.departures
            ],
            workflow_active=view.workflow_active,
            workflow_completed=view.workflow_completed,
            workflow_progress={key: p.state for key, p in view.step_progress.items()},
            workflow_run_to=view.run_to,
            workflow_run_skips={key: list(skips) for key, skips in overview.run_skips.items()},
            settings=view.settings,
            bindings=view.bindings,
            last_entry_number=view.last_number,
            open_turn=OpenTurnBody.of(overview),
            awaiting_approvals=[
                AwaitingApproval(turn_id=str(turn.turn_id), pending_approval=turn.pending_approval)
                for turn in overview.awaiting_approvals
            ],
            open_human_step_entry=(
                view.open_human_step.request_entry if view.open_human_step is not None else None
            ),
            serves_participants=overview.serves_participants,
            waiting_for_sender=list(overview.waiting_for_sender),
            imported_example=overview.imported_example,
            kept_input_changes=list(view.kept_input_changes),
            latest_outcome=view.latest_outcome,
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
    """What waits for the signed-in user to decide, with what it is about: an offer of the
    host role made to them (`pending`), or a request for their role (`requested`, F55)."""

    project_id: str
    thread_title: str
    from_display_name: str
    to_display_name: str

    @classmethod
    def of_open(cls, open_offer: OpenHostOffer, names: Mapping[str, str], now: datetime) -> Self:
        offer = open_offer.offer
        return cls(
            **HostOfferBody.of(offer, now).model_dump(),
            project_id=str(open_offer.thread.project_id),
            thread_title=open_offer.thread.title,
            from_display_name=names.get(str(offer.from_user), ""),
            to_display_name=names.get(str(offer.to_user), ""),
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
