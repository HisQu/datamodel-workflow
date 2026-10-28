"""Request and response bodies of the Thread routes.

Settings, bindings, mentions and entries are module C's own models, so the HTTP shape is
the stored shape and the live-socket shape (threads.md T-17); nothing is defined twice.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from dmw.api.routes.threads.memory_bodies import KeepMemoryBody
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads import (
    AgentSetupKind,
    ForkPreview,
    ForkRequest,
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
    StepProgressState,
    StoredHostOffer,
    StructuredOutput,
    ThreadBindings,
    ThreadEntry,
    ThreadOverview,
    ThreadSettings,
    ThreadState,
    TurnExecutor,
    TurnKind,
    TurnRecord,
    TurnState,
    WorkflowEventKind,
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
    client_request_id: ClientKey
    input_values: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="Values for the Workflow's inputs, by exposed input name, or by "
        "destination (`<flat step key>.<input>`) for a step input the start asks for "
        "(ADR-0032 D7). Each step takes its own when it runs. Checked as `prepare` checks "
        "them; a missing one is not refused.",
    )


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


class ForkRequestBody(_Body):
    """What a fork asks for; its preview takes the same (D37)."""

    at_entry: int
    bindings: ThreadBindings | None = None
    workflow: VersionRefText | None = None
    continue_with_step: str | None = None
    """The step to continue with; by default the first step the fork does not keep: one
    that changed, was not done or skipped at the fork point, or works on other material."""
    corpus_version: VersionRefText | None = None
    """Another version of the Thread's corpus, `<corpus id>@<commit>`: the subject and
    selection follow their documents into it (D6)."""

    def request(self) -> ForkRequest:
        return ForkRequest(
            at_entry=self.at_entry,
            bindings=self.bindings,
            workflow=VersionRef.parse(self.workflow) if self.workflow is not None else None,
            continue_with_step=self.continue_with_step,
            corpus_version=(
                CollectionVersionRef.parse(self.corpus_version)
                if self.corpus_version is not None
                else None
            ),
        )


class ForkBody(ForkRequestBody):
    title: Title
    client_request_id: ClientKey


class ForkPreviewStepBody(_Body):
    step_key: str
    step: str
    """The step version the fork's Workflow runs under this key, which names it."""
    state: StepProgressState
    """The progress the step starts with in the fork."""
    kept: bool
    """It keeps its result from the fork point (done or skipped there)."""


class ForkPreviewBody(_Body):
    """What a fork would keep and run, from the same plan as the fork; nothing is
    written (D37)."""

    at_entry: int
    workflow: str | None
    bindings: ThreadBindings
    continue_with_step: str | None
    """The step that runs from the fork point on; `None` when nothing is due."""
    steps: list[ForkPreviewStepBody]
    """The fork's Workflow steps in order; empty for a free Thread."""
    kept_input_changes: list[KeptInputChange]
    """Kept steps that read an item which has another version at the fork's content version."""

    @classmethod
    def of(cls, preview: ForkPreview) -> Self:
        plan, view = preview.plan, preview.view
        steps = plan.outline.steps if plan.outline is not None else ()
        return cls(
            at_entry=plan.at_entry,
            workflow=plan.workflow,
            bindings=plan.bindings,
            continue_with_step=next(
                (
                    step.key
                    for step in steps
                    if view.step_progress[step.key].state is StepProgressState.DUE
                ),
                None,
            ),
            steps=[
                ForkPreviewStepBody(
                    step_key=step.key,
                    step=str(step.step),
                    state=view.step_progress[step.key].state,
                    kept=view.step_progress[step.key].state
                    in {StepProgressState.DONE, StepProgressState.SKIPPED},
                )
                for step in steps
                if step.key in view.step_progress
            ],
            kept_input_changes=list(plan.kept_input_changes),
        )


class ForkPointBody(_Body):
    """The Thread as it was at an entry: what a fork there inherits unless it names
    other versions (T-10, RF-04)."""

    at_entry: int
    bindings: ThreadBindings
    workflow: str | None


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


class OpenTurnBody(_Body):
    turn_id: str
    state: TurnState | None
    turn_kind: TurnKind
    executor: TurnExecutor
    """Who runs it: the agent, or a tool (no agent works on a tool step)."""
    step_key: str | None
    request_entry: int
    requested_at: datetime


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
                    executor=open_turn.executor,
                    step_key=open_turn.step_key,
                    request_entry=open_turn.request_entry,
                    requested_at=open_turn.requested_at,
                )
                if open_turn is not None
                else None
            ),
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
