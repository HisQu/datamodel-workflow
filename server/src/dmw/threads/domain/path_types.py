"""The values the runner decides on: a Workflow's outline and the folded view of a path
(threads.md T-7). Built by `path_view.fold_path`."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Literal

from dmw.content.public.process import DESTINATION_SEPARATOR, OutputPartName, handed_on
from dmw.threads.domain.lifecycles import StepProgressState

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.content.public.process import (
        BuiltinToolRef,
        CapabilityRequirement,
        ResolvedOutcome,
        StepStart,
        ValueKind,
        WorkflowRole,
    )
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.answering import FailedReply, UncoveredMessage
    from dmw.threads.domain.entries import KeptInputChange, OutcomeNoticePayload
    from dmw.threads.domain.lifecycles import ThreadState
    from dmw.threads.domain.path_corrections import AskedCorrection
    from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
    from dmw.threads.domain.turn_entries import StepPlacement, StructuredOutput
    from dmw.threads.domain.workflow_event_entries import RunValues
    from dmw.threads.ports import RunPermission
    from dmw.threads.protocol.turns import TurnKind, TurnOutcome

type StepKind = Literal["agent", "human", "tool"]


@dataclass(frozen=True, slots=True)
class OutlineStep:
    key: str
    step: VersionRef
    start: StepStart
    kind: StepKind
    role: WorkflowRole
    input_bindings: Mapping[str, tuple[str, str]]
    """Input slot → (earlier step key, output part)."""
    requirements: tuple[CapabilityRequirement, ...] | None
    """What an agent step requires of a model; `None` for a human or tool step."""
    runs_on_server: bool
    """A tool step with a built-in tool: it needs no connector (processes.md P-3)."""
    starts_sub_runs: bool = False
    """A built-in tool step that runs units as sub-Runs on the Run's connector, with the Run's
    LLM (`batch_catalogue.SUB_RUN_TOOLS`): the server runs the step, but its units need both."""
    asks_for_workspace_file: bool = False
    """A human step whose answer names a file in the host's workspace (Q-81), which a later
    tool step reads there."""
    reviews: tuple[str, str] | None = None
    """A `review_output` human step: the (earlier step key, output part) its reviewed input
    is bound to (W-11)."""
    decides_results: bool = False
    """A `decide_results` human step: curators accept the knowledge data here, and a
    deferred review of its result is taken up here (ADR-0047, D3)."""
    decides: tuple[str, str] | None = None
    """A `decide_results` human step: the (earlier step key, output part) the input it decides
    is bound to; `None` when that input is no output of this Run (a run's value)."""
    placement: StepPlacement | None = None
    """Where the step is placed: the Workflow version that places it itself and its key
    there (`FlatWorkflow.placement`)."""
    needs: RunPermission | None = None
    """A built-in tool step's: the permission its tool runs under, if any."""
    builtin_tool: BuiltinToolRef | None = None
    """A built-in tool step's tool, whose own input readers check a start's values
    (`BUILTIN_START_READERS`); `None` for any other step."""


type PersonInputs = Mapping[str, frozenset[str]]
"""Step key → the required inputs a person still gives first, as module B plans them with
what has run (`wiring_facts.person_inputs`; W-7 as amended, option B, accepted by Johannes,
27 Oct). Such a step does not start by itself; the person runs it with them (F33)."""

NO_PERSON_INPUTS: Final[PersonInputs] = MappingProxyType({})
"""A path that follows no Workflow."""


@dataclass(frozen=True, slots=True)
class WorkflowOutline:
    """What the runner needs of a Workflow version: its flattened steps in order
    (processes.md P-13)."""

    workflow: VersionRef
    steps: tuple[OutlineStep, ...]
    outcomes: tuple[ResolvedOutcome, ...] | None = None
    """What a run must show to have done what the Workflow promises (W-22), each with the flat
    step and part it reads (ADR-0043 D7); `None`: none declared."""

    def step(self, key: str) -> OutlineStep | None:
        return next((step for step in self.steps if step.key == key), None)

    @property
    def needs(self) -> frozenset[RunPermission]:
        """What starting and answering a Run of it needs: its tool steps' permissions."""
        return frozenset(step.needs for step in self.steps if step.needs is not None)

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(step.key for step in self.steps)

    def steps_after(self, key: str) -> tuple[OutlineStep, ...]:
        """The steps after `key`, in order; none for a key the outline lacks."""
        keys = self.keys
        return self.steps[keys.index(key) + 1 :] if key in keys else ()

    def following(self, key: str) -> OutlineStep | None:
        after = self.steps_after(key)
        return after[0] if after else None

    def reviewer_of(self, key: str, part: str) -> OutlineStep | None:
        """The first `review_output` step that reviews this step's output part."""
        return next((step for step in self.steps if step.reviews == (key, part)), None)

    def reviews_of(self, key: str) -> tuple[OutlineStep, ...]:
        """Every `review_output` step over this step's outputs, and every review of those
        reviews, a branching chain included (D22 (3)), in order. A review binds an earlier
        step only, so one pass in order finds them all."""
        reviewed = {key}
        found: list[OutlineStep] = []
        for step in self.steps:
            if step.reviews is not None and step.reviews[0] in reviewed:
                found.append(step)
                reviewed.add(step.key)
        return tuple(found)

    def handed_on(
        self, progress: Mapping[str, StepProgress], outputs: Collection[tuple[str, str]]
    ) -> Mapping[tuple[str, str], tuple[str, str]]:
        """What each review passed over hands on, by module B's rule (`handed_on`)."""
        return handed_on(
            {step.key: step.reviews for step in self.steps if step.reviews is not None},
            {key for key, found in progress.items() if found.state is StepProgressState.SKIPPED},
            outputs,
        )

    def takes_up_review(self, key: str) -> bool:
        """Whether a later step takes this review up when it is passed over: a step that
        accepts the output this review's chain reviews (`decides`), or a review's result in
        that chain, as acceptance takes up the chain itself (`require_reviewed`, by
        `reviews_of`). Such a review is deferred, not skipped (ADR-0047, D3)."""
        return any(
            later.decides is not None
            and key in {review.key for review in self.reviews_of(self._reviewed(later.decides[0]))}
            for later in self.steps_after(key)
        )

    def _reviewed(self, key: str) -> str:
        """The step whose output the review chain `key` belongs to reviews; `key` itself
        when it is no review."""
        step = self.step(key)
        while step is not None and step.reviews is not None:
            key = step.reviews[0]
            step = self.step(key)
        return key

    def last_reviewer_of(self, key: str, part: str) -> OutlineStep | None:
        """The last review of a chain over this step's output part: each later review
        reviews the earlier one's `result` (D22 (3))."""
        reviewer = self.reviewer_of(key, part)
        # An input binding names an earlier step only, so the chain ends.
        while reviewer is not None and (
            later := self.reviewer_of(reviewer.key, OutputPartName.RESULT)
        ):
            reviewer = later
        return reviewer


class TurnExecutor(StrEnum):
    """What runs a turn: the host's agent, or a pinned tool on the host's PC or the server
    (processes.md P-1). A tool turn has no agent, so nobody says "Agent working" for it."""

    AGENT = "agent"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class OpenTurn:
    turn_id: str
    request_entry: int
    requested_at: datetime
    """When the request entry was appended: what a step's elapsed time counts from."""
    turn_kind: TurnKind
    executor: TurnExecutor
    runs_on_server: bool
    """Its request says the server runs it (`ToolTurnRequestedPayload.runs_on_server`): known
    from the request on, before its turn record is written."""
    step_key: str | None
    covers: tuple[int, ...]
    replaceable: bool = False
    """It goes on in an earlier session (`continue`, `resume`): refused as gone, its step
    earns one replacement in a new session (T-5), which is never replaceable itself."""


@dataclass(frozen=True, slots=True)
class CalledRun:
    """A tool run an agent's `run_tool` call asked for that has not finished (W2-6)."""

    request_entry: int
    step_key: str | None
    """The step its agent turn ran when it asked; `None` for a reply's run."""


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A tool run an agent's `run_tool` call asked for, open or finished (WD-4 L-2a)."""

    turn_id: str
    request_entry: int
    agent_request: int | None
    """The request entry of the agent turn that asked: what joins the call to its step's
    attempt (`step_requests`); `None` for a reply's call."""
    tool: str
    tool_name: str
    finished_entry: int | None = None
    outcome: TurnOutcome | None = None
    left_open: bool = False
    """Asked on the path this branch forked from and not finished there before the fork: it
    finishes on that path, never on this one, so it is history here, never active (L2-C2)."""


@dataclass(frozen=True, slots=True)
class OpenHumanStep:
    request_entry: int
    step_key: str
    response_kind: str
    """Its response's `kind`, which names who may answer it (`answering.request_audience`)."""
    change_set_id: str | None = None
    """The change set a review request decides (`HumanStepRequestedPayload.reviewed_change_set`)."""


@dataclass(frozen=True, slots=True)
class StepProgress:
    state: StepProgressState
    automatic_eligible: bool
    """Became due through progress in this Thread, and not requested since."""
    retry_fresh: bool = False
    """Its last turn failed because the connector no longer had the agent session, before
    any provider was contacted: the runner requests it once more, as fresh (T-5). Set only
    for a turn that went on in an earlier session (`OpenTurn.replaceable`); the replacement
    opens a new one, so if it fails too the step waits for a person."""
    retry_talk: int | None = None
    """With `retry_fresh`: the request entry of the talk whose resume found no session; the
    runner requests that talk once more, rebuilt (F105)."""
    cancelled: bool = False
    """Failed because a person cancelled its turn: it stops and reruns as a failed step does,
    and reads as cancelled, the word its turn's ending says, never as failed."""


@dataclass(frozen=True, slots=True)
class PartOutput:
    """The latest output of one step part on the path."""

    entry: int
    kind: ValueKind
    text: str | None
    structured: StructuredOutput | None
    step: str | None = None
    """The step version that made it, as its request named it; `None` for a fork point's
    correction base."""


@dataclass(frozen=True, slots=True)
class Departure:
    """A switch away from a Workflow the Thread followed (F126), as its `started` entry
    recorded it."""

    workflow: str
    """The Workflow version left."""
    after_step: str | None
    """Its furthest step that was done or skipped, if any."""


@dataclass(frozen=True, slots=True)
class EarlierOutput:
    """An output a step of a Workflow the Thread followed before made: the latest of its step
    part when the Thread switched Workflow (F126)."""

    workflow: str
    """The Workflow version it ran under."""
    step_key: str
    part: str
    output: PartOutput


@dataclass(frozen=True, slots=True)
class NoticedOutcome:
    """A change set's latest outcome on the path, as module B's notice recorded it
    (ADR-0026-D4)."""

    entry: int
    notice: OutcomeNoticePayload


@dataclass(frozen=True, slots=True)
class PathView:
    thread_id: str
    last_number: int
    first_own_number: int
    project_id: str
    title: str
    state: ThreadState
    host: str
    attached_connector: str | None
    settings: ThreadSettings
    bindings: ThreadBindings
    workflow: str | None
    workflow_active: bool
    start_values: Mapping[str, JsonValue]
    """The start's values for the Workflow's step inputs, by destination (ADR-0032 D7)."""
    completed_entry: int | None
    """The runner's `completed` event of the Workflow followed now, while no step ran again
    since (E-02); `None` while it is not completed."""
    open_turn: OpenTurn | None
    open_human_step: OpenHumanStep | None
    last_turn_outcome: TurnOutcome | None
    """The outcome of the last finished turn; `None` before any, or once another is requested."""
    uncovered_messages: tuple[UncoveredMessage, ...]
    held_messages: frozenset[int]
    """Uncovered messages the runner does not ask again by itself (`PendingMessages.held`)."""
    failed_reply: FailedReply | None
    """The latest reply turn, when it failed and no turn was requested since (A3-3)."""
    step_progress: Mapping[str, StepProgress]
    outputs: Mapping[tuple[str, str], PartOutput]
    """(step key, part) → its latest output, of the Workflow the Thread follows now."""
    blocked_candidates: frozenset[str]
    earlier_outputs: tuple[EarlierOutput, ...] = ()
    """What the steps of the Workflows the Thread followed before made, oldest first (F126)."""
    carried: Mapping[str, EarlierOutput] = field(default_factory=lambda: MappingProxyType({}))
    """The outputs a switch to the Workflow followed now carried into its step inputs, by
    destination (`<flat step key>.<input>`, F126)."""
    departures: tuple[Departure, ...] = ()
    """Each switch away from a Workflow, in order, as its entry recorded it (F126)."""
    superseded_requests: frozenset[int] = frozenset()
    kept_input_changes: tuple[KeptInputChange, ...] = ()
    """Notes on kept steps the path's latest fork recorded, for the steps that have not run
    again since (threads.md, As built: fork continuation and reruns)."""
    latest_outcome: OutcomeNoticePayload | None = None
    """The latest outcome of a change set the Thread proposed or reviews (ADR-0026-D4)."""
    run_to: str | None = None
    """The step the host runs the Workflow to (F100): until it is done or skipped, the steps
    up to it start by themselves, also those that start on request."""
    run_values: RunValues | None = None
    """The values sent with that run for its current step, until that step is requested."""
    handed_on: Mapping[tuple[str, str], tuple[str, str]] = field(
        default_factory=lambda: MappingProxyType({})
    )
    """Each passed-over review's result → the part it hands on (`WorkflowOutline.handed_on`)."""
    sent_back_comments: Mapping[str, UncoveredMessage] = field(
        default_factory=lambda: MappingProxyType({})
    )
    """Step key → the curator's comment of a send-back to it (ADR-0026 Q6): the step's next
    turn hands it over, whatever its session."""
    open_called_runs: Mapping[str, CalledRun] = field(default_factory=lambda: MappingProxyType({}))
    tool_calls: tuple[ToolCall, ...] = ()
    """Every `run_tool` call of this path, open or finished, in the order asked (WD-4 L-2a)."""
    """Turn ID → each tool run an agent's `run_tool` call asked for that has not finished;
    these run inside their agent turn, beside `open_turn` (W2-6)."""
    step_requests: Mapping[str, int] = field(default_factory=lambda: MappingProxyType({}))
    """Step key → its latest request entry, of the Workflow followed now: where its current
    attempt starts (W-22)."""
    change_set_outcomes: Mapping[str, NoticedOutcome] = field(
        default_factory=lambda: MappingProxyType({})
    )
    """Change set ID → its latest outcome on the path (W-22)."""
    """Human step requests withdrawn because an earlier step ran again (RF-03)."""
    asked_correction: AskedCorrection | None = None
    """A correction a finished reply handed to the waiting review's talk (`path_corrections`)."""

    @property
    def workflow_completed(self) -> bool:
        return self.completed_entry is not None

    def carried_output(self, step_key: str, slot: str) -> EarlierOutput | None:
        """The output a switch carried into the input `slot` of the step (F126)."""
        return self.carried.get(f"{step_key}{DESTINATION_SEPARATOR}{slot}")

    def carried_slots(self, step_key: str) -> frozenset[str]:
        """The inputs of the step a switch carried an output into (F126)."""
        prefix = f"{step_key}{DESTINATION_SEPARATOR}"
        return frozenset(
            slot
            for destination in self.carried
            if destination.startswith(prefix)
            and DESTINATION_SEPARATOR not in (slot := destination.removeprefix(prefix))
        )

    def run_values_for(self, step_key: str | None) -> Mapping[str, JsonValue]:
        """The values a run to a step sent for `step_key` (PC-3); none for another step."""
        values = self.run_values
        return {} if values is None or values.step_key != step_key else values.values

    def attempt_output(self, step_key: str, part: str) -> PartOutput | None:
        """The part's latest output, if the step's current attempt made it (`_of_attempt`)."""
        output = self.outputs.get((step_key, part))
        return output if output is not None and self._of_attempt(step_key, output) else None

    def attempts_outputs(self) -> dict[str, dict[str, PartOutput]]:
        """Step key → part → the latest output its current attempt made, in one pass."""
        grouped: dict[str, dict[str, PartOutput]] = {}
        for (step_key, part), output in self.outputs.items():
            if self._of_attempt(step_key, output):
                grouped.setdefault(step_key, {})[part] = output
        return grouped

    def open_calls_of(self, agent_request: int) -> frozenset[str]:
        """The open `run_tool` runs that the agent turn requested at `agent_request` asked for."""
        return frozenset(
            call.turn_id
            for call in self.tool_calls
            if call.agent_request == agent_request and call.turn_id in self.open_called_runs
        )

    def attempts_calls(self) -> dict[str, list[ToolCall]]:
        """Step key → the `run_tool` calls of its current attempt, in the order asked: those
        whose agent turn its latest request started (L2-C2); a reply's call is no step's."""
        steps = {entry: key for key, entry in self.step_requests.items()}
        grouped: dict[str, list[ToolCall]] = {}
        for call in self.tool_calls:
            step_key = steps.get(call.agent_request) if call.agent_request is not None else None
            if step_key is not None:
                grouped.setdefault(step_key, []).append(call)
        return grouped

    def _of_attempt(self, step_key: str, output: PartOutput) -> bool:
        """An output is the step's current attempt's when it came after the step's latest
        request: never an earlier attempt's (W-22), and none before a request."""
        requested = self.step_requests.get(step_key)
        return requested is not None and output.entry > requested
