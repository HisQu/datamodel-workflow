"""The status projection of a Thread (W-22), the same on its list line, its overview and its
live state, and what the overview and the live state both say of it now (`ThreadFacts`).

`thread_status` decides each value; these models carry it to the web app, which presents and
translates it. `revision` orders whole messages: of two about the same Thread, the one with
the higher revision is newer, and of two with the same revision the one that arrived later
(`persistence/threads.py`). Exported with the live messages and in the OpenAPI document.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.content.public.process import KEY_SEPARATOR, ValueKind
from dmw.threads.domain.answering import RequestAudience, request_audience
from dmw.threads.domain.capability_basis import RouteUnavailability
from dmw.threads.domain.entries import KeptInputChange, OutcomeNoticePayload
from dmw.threads.domain.lifecycles import StepProgressState, ThreadState, TurnState
from dmw.threads.domain.path_types import TurnExecutor
from dmw.threads.domain.run_needs import RunNeeds
from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
from dmw.threads.domain.thread_status import (
    SETTLED_SHOWN,
    StepDisplayState,
    ThreadDisplayStatus,
    WaitKind,
    display_status,
    group_display_state,
    step_display_state,
    turn_display_state,
)
from dmw.threads.domain.turn_entries import AnnotationSet, InstanceDataSet, ToolValueOutput
from dmw.threads.domain.values import ThreadsModel
from dmw.threads.domain.workflow_outcome import NOT_DECLARED, WorkflowOutcome
from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
from dmw.threads.protocol.turns import TurnKind, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.threads.domain.path_types import PartOutput, PathView, ToolCall
    from dmw.threads.domain.thread_status import FoldedStatus, FoldedStep, TurnWait


class WaitingTool(ThreadsModel):
    reference: str
    """`<item>@<version>`, as the host's PC approves it."""
    name: str


class ProjectedWait(ThreadsModel):
    """An open turn that waits: the open turn, or a tool run its agent asked for."""

    kind: WaitKind
    turn_id: str
    request_entry: int
    step_key: str | None
    """The step it belongs to: the open turn's, or the agent turn's that asked for the run."""
    since: datetime | None = None
    """When it started waiting for a free slot (X-2)."""
    approval: PendingToolApproval | None = None
    """The request the host may answer in the Thread (connector.md TA-6); `None` from a
    connector that can't be answered from there."""
    tool: WaitingTool | None = None
    """The tool version it runs, from its request entry; `None` on a list line, which reads no
    entries."""


class ProjectedHumanStep(ThreadsModel):
    """The person step waiting for its answer. It stays open when the Thread leaves its
    Workflow (W22-D2, provisional); a rerun or a switch withdraws it (`superseded_requests`)."""

    request_entry: int
    step_key: str
    response_kind: str
    audience: RequestAudience
    """Who may answer it (W-22 slice 1)."""
    workflow_left: bool = False
    """The Run left its Workflow while it waits; the request stays open."""
    change_set_id: str | None = None
    """The change set a review request decides: the review's identity, which a step key isn't,
    as another Workflow may use the same key."""


class ProjectedWorkflow(ThreadsModel):
    reference: str
    """The Workflow version the Thread follows."""
    active: bool
    """`False` once the Thread left it."""
    completed: bool
    """Every step is done or skipped, and none ran again since."""
    completed_entry: int | None = None
    """The entry that recorded it completed: its evidence."""
    outcome: WorkflowOutcome = NOT_DECLARED
    """Whether the run did what the Workflow promises, apart from its completion (W-22)."""


class ProjectedStep(ThreadsModel):
    step_key: str
    progress: StepProgressState
    display_state: StepDisplayState
    missing_inputs: list[str] = Field(default_factory=list)
    """The inputs a person gives first, while it needs input."""


VALUE_TEXT_CHARACTERS: Final = 160
"""How much of a text a value carries: a card's line; its entry in the Run view shows it all."""
DETAIL_VALUES: Final = 400
"""How many values one detail carries at most, in the Workflow's order; the rest are counted."""
_SHOWN_AS_TEXT: Final = frozenset({ValueKind.TEXT, ValueKind.CHOICE})
"""The kinds whose value a card shows as words; any other kind it names."""


class ProjectedValue(ThreadsModel):
    """A value a step's attempt made, as a person reads it at a glance: how a text begins, or
    how many a set holds. The entry that holds it shows all of it."""

    name: str
    """The output part."""
    kind: ValueKind
    entry: int
    """The entry that holds it, where the Run view opens it."""
    text: str | None = None
    """A text's or a choice's beginning, cut to `VALUE_TEXT_CHARACTERS`."""
    count: int | None = None
    """How many a set holds: annotations, statements, text units, a list."""


class StepAttempt(ThreadsModel):
    """A step's latest attempt in the Workflow the Thread follows now (WD-4); what it shows
    is that attempt's own, never an earlier one's (W-22)."""

    request_entry: int
    """Where it starts."""
    outputs: list[ProjectedValue] = Field(default_factory=list)
    """The latest output of each part it made so far."""
    outputs_omitted: int = 0
    """Its outputs left out once the detail carries `DETAIL_VALUES`; the Run view shows them."""
    tool_runs: list[ProjectedToolRun] = Field(default_factory=list)
    """The tool runs its agent asked for (`run_tool`), open ones first, then in the order
    asked (WD-4 L-2a, L2-C2), within the same `DETAIL_VALUES`."""
    tool_runs_omitted: int = 0
    """Its tool runs left out once the detail carries `DETAIL_VALUES`."""


class ProjectedToolRun(ThreadsModel):
    """A tool run an agent's `run_tool` call asked for in a step's latest attempt."""

    turn_id: str
    request_entry: int
    tool: str
    """The tool version it runs."""
    tool_name: str
    display_state: StepDisplayState | None
    """By C's one turn rule while open (D2-6); done or failed once finished; at read time.
    `None` for a run left open on the path a fork came from: not finished here (`left_open`)."""
    finished_entry: int | None = None
    left_open: bool = False


class StepDetail(ProjectedStep):
    """A step with its latest attempt: the detail the overview and the live state carry; a
    list line carries `ProjectedStep` only."""

    attempt: StepAttempt | None = None
    """`None` before the step's first request."""


class ProjectedGroup(ThreadsModel):
    """A sub-workflow of the Workflow the Thread follows: its steps taken together."""

    group_key: str
    """Its flattened key: the prefix of its steps' keys."""
    display_state: StepDisplayState
    settled_steps: int
    """How many of its steps are done or skipped: a group that stopped part way says so."""
    steps: int


class ThreadProjection(ThreadsModel):
    """A Thread's status, as its list line, overview and live state all carry it."""

    revision: int
    """The server's order of what is said about the Thread (see the module)."""
    through_entry: int
    """The entry the folded facts reflect; the newest entry may be later."""
    display_status: ThreadDisplayStatus
    waits: list[ProjectedWait] = Field(default_factory=list)
    open_human_step: ProjectedHumanStep | None = None
    workflow: ProjectedWorkflow | None = None
    current_step: ProjectedStep | None = None
    """The step the Thread is at, while its Workflow is active and not completed."""


class ProjectedTurn(ThreadsModel):
    turn_id: str
    turn_kind: TurnKind
    executor: TurnExecutor
    """Who runs it: the agent, or a tool (no agent works on a tool step)."""
    runs_on_server: bool
    """Its record says the server runs it (a built-in tool, P-3): no PC is part of it, also once
    the server claimed it (`dispatched`)."""
    step_key: str | None
    request_entry: int
    requested_at: datetime
    """When it was requested: what the step's elapsed time counts from."""
    state: TurnState | None
    """`None` while its record is being written."""
    display_state: StepDisplayState
    """What it shows, by C's one turn rule (`turn_display_state`; WD-4 L-2a, D2-6): worked out
    at read time from its record and waits, never stored."""


class OpenRun(ThreadsModel):
    """A tool run the agent asked for (`run_tool`) that has not finished (W2-6)."""

    turn_id: str
    request_entry: int
    display_state: StepDisplayState
    """What it shows, by the same rule as the open turn (D2-6), at read time."""


class ThreadDetail(ThreadsModel):
    """The step and turn detail of the same projection: on the overview and the live state."""

    open_turn: ProjectedTurn | None = None
    open_runs: list[OpenRun] = Field(default_factory=list)
    steps: list[StepDetail] = Field(default_factory=list)
    """Every step of the Workflow the Thread follows, in its order."""
    groups: list[ProjectedGroup] = Field(default_factory=list)
    """Each sub-workflow of it, outer before inner, in the order of its first step."""
    run_to: str | None = None
    """The step the host runs the Workflow to (F100), until it is done or skipped."""
    run_skips: dict[str, list[str]] = Field(default_factory=dict)
    """For each step, the steps on request a run to it skips (PC-4)."""
    superseded_requests: list[int] = Field(default_factory=list)
    """Person step requests a rerun or a switch withdrew (RF-03): history, not to be answered."""


class Departure(ThreadsModel):
    """A switch away from a Workflow (F126), as its entry recorded it."""

    workflow: str
    """The Workflow version left."""
    after_step: str | None
    """Its furthest step that was done or skipped; `None` when none was."""


class ThreadFacts(ThreadsModel):
    """What a Thread's overview and its live state both say of it now. The newer of the two
    by `projection.revision` is current, so nothing is read again for an entry."""

    state: ThreadState
    host: str
    attached_connector: str | None
    connector_online: bool
    route_unavailable_because: RouteUnavailability | None
    """Why the attached connector can't run the Thread's replies now, by its latest report,
    as preparation and dispatch decide it (CP-11, Q-93); `None` when it can, or when no
    connector is attached or no route is chosen."""
    title: str
    settings: ThreadSettings
    bindings: ThreadBindings
    departures: list[Departure] = Field(default_factory=list)
    """Each switch away from a Workflow, in order (F126)."""
    serves_participants: bool
    """The attached connector also runs other participants' turns (a server host,
    ADR-0023); a PC's runs only its host's (R2)."""
    needs: RunNeeds
    """Whether the Run needs a DMW Connector and an LLM, by the process schema it follows
    (`run_needs_of`): the Run view shows where it runs, its LLM and the message field for an
    agent only where it does."""
    waiting_for_sender: list[int] = Field(default_factory=list)
    """Messages, by entry number, that wait until their sender holds the Thread (T-6, R2)."""
    kept_input_changes: list[KeptInputChange] = Field(default_factory=list)
    """Steps kept at the fork that read an item with a newer version now, until they run
    again: a quiet note on the kept result."""
    latest_outcome: OutcomeNoticePayload | None = None
    """What became of the latest change set the Thread proposed or reviews (ADR-0026-D4)."""
    projection: ThreadProjection
    detail: ThreadDetail


def thread_projection(  # noqa: PLR0913 - the fold, and what the open turn's record says
    folded: FoldedStatus,
    *,
    revision: int,
    open_turn_state: TurnState | None,
    waits: Sequence[TurnWait],
    open_turn_on_server: bool,
    tools: Mapping[int, WaitingTool] | None = None,
) -> ThreadProjection:
    """`open_turn_state`: the open turn's record's state, `None` while it is written;
    `open_turn_on_server`: its record says the server runs it; `waits`:
    the Thread's waiting turns; `tools`: each waiting turn's tool by its request entry, where
    the entries were read."""
    current = folded.current_step
    human = folded.open_human_step
    workflow = folded.workflow
    return ThreadProjection(
        revision=revision,
        through_entry=folded.through_entry,
        display_status=display_status(
            folded,
            open_turn_state=open_turn_state,
            waits=waits,
            open_turn_on_server=open_turn_on_server,
        ),
        waits=[
            ProjectedWait(
                kind=wait.kind,
                turn_id=wait.turn_id,
                request_entry=wait.request_entry,
                step_key=folded.step_of(wait.turn_id),
                since=wait.since,
                approval=wait.approval,
                tool=(tools or {}).get(wait.request_entry),
            )
            for wait in waits
        ],
        open_human_step=(
            ProjectedHumanStep(
                request_entry=human.request_entry,
                step_key=human.step_key,
                response_kind=human.response_kind,
                audience=request_audience(human.response_kind, folded.state),
                workflow_left=workflow is not None and not workflow.active,
                change_set_id=human.change_set_id,
            )
            if human is not None
            else None
        ),
        workflow=(
            ProjectedWorkflow(
                reference=workflow.reference,
                active=workflow.active,
                completed=workflow.completed,
                completed_entry=workflow.completed_entry,
                outcome=workflow.outcome,
            )
            if workflow is not None
            else None
        ),
        current_step=(
            projected_step(
                current,
                folded,
                open_turn_state=open_turn_state,
                waits=waits,
                open_turn_on_server=open_turn_on_server,
            )
            if current is not None
            else None
        ),
    )


def projected_step(
    step: FoldedStep,
    folded: FoldedStatus,
    *,
    open_turn_state: TurnState | None,
    waits: Sequence[TurnWait],
    open_turn_on_server: bool,
) -> ProjectedStep:
    return ProjectedStep(
        step_key=step.step_key,
        progress=step.progress,
        missing_inputs=list(step.missing_inputs),
        display_state=step_display_state(
            step,
            folded,
            open_turn_state=open_turn_state,
            waits=waits,
            open_turn_on_server=open_turn_on_server,
        ),
    )


def step_details(  # noqa: PLR0913 - the fold, its steps, and what the turns' records say
    steps: Sequence[FoldedStep],
    folded: FoldedStatus,
    view: PathView,
    *,
    turn_states: Mapping[str, TurnState],
    waits: Sequence[TurnWait],
    open_turn_on_server: bool,
) -> list[StepDetail]:
    """Each step with its latest attempt (WD-4): at most `DETAIL_VALUES` values and tool runs
    in all, in the Workflow's order, each attempt counting what it left out. The steps'
    outputs and calls are grouped in one pass each (`PathView.attempts_outputs`,
    `attempts_calls`). `turn_states`: the record's state of each open turn by its ID, the
    agent's tool runs included; a turn whose record is being written has none."""
    made = view.attempts_outputs()
    called = view.attempts_calls()
    open_turn_state = (
        turn_states.get(folded.open_turn_id) if folded.open_turn_id is not None else None
    )
    room = DETAIL_VALUES
    details: list[StepDetail] = []
    for step in steps:
        shown = projected_step(
            step,
            folded,
            open_turn_state=open_turn_state,
            waits=waits,
            open_turn_on_server=open_turn_on_server,
        )
        requested = view.step_requests.get(step.step_key)
        attempt: StepAttempt | None = None
        if requested is not None:
            outputs = list(made.get(step.step_key, {}).items())
            kept = outputs[:room]
            room -= len(kept)
            calls = sorted(
                called.get(step.step_key, []),
                key=lambda call: call.finished_entry is not None or call.left_open,
            )
            kept_calls = calls[:room]
            room -= len(kept_calls)
            attempt = StepAttempt(
                request_entry=requested,
                outputs=[projected_value(part, output) for part, output in kept],
                outputs_omitted=len(outputs) - len(kept),
                tool_runs=[_projected_run(call, folded, waits, turn_states) for call in kept_calls],
                tool_runs_omitted=len(calls) - len(kept_calls),
            )
        details.append(StepDetail(**dict(shown), attempt=attempt))
    return details


def _projected_run(
    call: ToolCall,
    folded: FoldedStatus,
    waits: Sequence[TurnWait],
    turn_states: Mapping[str, TurnState],
) -> ProjectedToolRun:
    """A call as its step shows it: by its outcome once finished, a cancelled one failed as a
    step's is; one left open before a fork with no state, never active and never read from the
    parent's record (C1-02); else by C's one turn rule from its record and waits."""
    state: StepDisplayState | None
    if call.left_open:
        state = None
    elif call.finished_entry is not None:
        state = (
            StepDisplayState.DONE
            if call.outcome is TurnOutcome.COMPLETED
            else StepDisplayState.FAILED
        )
    else:
        state = turn_display_state(
            turn_states.get(call.turn_id),
            {wait.kind for wait in waits if wait.turn_id == call.turn_id},
            host_offline=folded.state is ThreadState.SAVED,
        )
    return ProjectedToolRun(
        turn_id=call.turn_id,
        request_entry=call.request_entry,
        tool=call.tool,
        tool_name=call.tool_name,
        display_state=state,
        finished_entry=call.finished_entry,
        left_open=call.left_open,
    )


def projected_value(name: str, output: PartOutput) -> ProjectedValue:
    """A value as a card names it: a text's or a choice's beginning, or a set's size; read
    from the output without rendering it. Another kind's string is an identifier, such as a
    kept memory's, never shown: its kind says what it is (Sol design review r1-F3)."""
    text: str | None = output.text if output.kind in _SHOWN_AS_TEXT else None
    count: int | None = None
    match output.structured:
        case AnnotationSet(annotations=annotations):
            count = len(annotations)
        case InstanceDataSet(statements=statements):
            count = len(statements)
        case ToolValueOutput(value=str() as value) if output.kind in _SHOWN_AS_TEXT:
            text = value
        case ToolValueOutput(value=list() as value):
            count = len(value)
        case _:
            pass
    return ProjectedValue(
        name=name,
        kind=output.kind,
        entry=output.entry,
        text=None if text is None else text[:VALUE_TEXT_CHARACTERS],
        count=count,
    )


def projected_groups(steps: Sequence[ProjectedStep]) -> list[ProjectedGroup]:
    """Each sub-workflow the flattened step keys name (`<group>.<step>`, nested groups by
    more prefixes), with its steps taken together (`group_display_state`) and how many of
    them settled."""
    inner: dict[str, list[StepDisplayState]] = {}
    for step in steps:
        parts = step.step_key.split(KEY_SEPARATOR)
        for depth in range(1, len(parts)):
            inner.setdefault(KEY_SEPARATOR.join(parts[:depth]), []).append(step.display_state)
    return [
        ProjectedGroup(
            group_key=key,
            display_state=group_display_state(states),
            settled_steps=sum(state in SETTLED_SHOWN for state in states),
            steps=len(states),
        )
        for key, states in inner.items()
    ]
