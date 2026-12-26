"""What a Thread shows of its status (W-22): one display status, and one display state per
Workflow step, from the folded path and what its open turns' records say now. Pure.

The fold (`path_fold`) stays the one state machine; this module only chooses what a person
sees when several things hold at once, so the Thread list, the Thread's page and its live
state say the same, and the web app translates these values (W-05) instead of deriving
them. `folded_status` is the part the Thread list stores (`persistence/threads.py`); the
waits come from the turn records, which change without an entry (TR-B1-01, X-2).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import CheckStatus
from dmw.threads.domain.lifecycles import StepProgressState, ThreadState, TurnState
from dmw.threads.domain.workflow_outcome import check_report_status, workflow_outcome
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence
    from datetime import datetime

    from dmw.threads.domain.path_types import (
        OpenHumanStep,
        PartOutput,
        PathView,
        PersonInputs,
        WorkflowOutline,
    )
    from dmw.threads.domain.workflow_outcome import WorkflowOutcome
    from dmw.threads.protocol.tool_approval_messages import PendingToolApproval


class ThreadDisplayStatus(StrEnum):
    """The one status of a Thread: its progress (FR-UI-3; F54's names where T3 Code has them).
    Whether it is connected is its `ThreadState`, no status (Johannes, 4 Nov 09:28: "i feel
    like some spillover has happened"; accepted 09:41 and 09:43)."""

    CLOSED = "closed"
    APPROVAL = "approval"
    """A tool waits for its PC owner to approve its version (TR-B1-01), the agent's tool runs
    included: a person has to act."""
    WAITING = "waiting"
    """The open turn has not started yet: it waits to be sent on, or for a free slot on the
    host's PC (X-2); it starts by itself."""
    OFFLINE = "offline"
    """The open turn waits for the host's PC: the Run is saved, so it can't start (WD-4 L-2a,
    taste r1 T1-2)."""
    WORKING = "working"
    INPUT = "input"
    """A person step waits for its answer."""
    READY = "ready"
    """Nothing runs or waits for an answer: its Workflow's next step waits for a person to start
    it or give its inputs."""
    FAILED = "failed"
    DONE = "done"
    """Nothing runs, waits or failed, and it finished: its Workflow completed, or, outside one,
    its agent answered (T3 Code's Completed)."""


class StepDisplayState(StrEnum):
    """What one Workflow step shows: its progress (T-7), split where a person sees a
    difference that progress alone does not name."""

    UPCOMING = "upcoming"
    """Not due: the sequence has not reached it."""
    READY = "ready"
    NEEDS_INPUT = "needs_input"
    """Due, and a person gives one of its inputs first (F33, point 8)."""
    INPUT = "input"
    """Its person step waits for an answer."""
    APPROVAL = "approval"
    OFFLINE = "offline"
    """Its turn waits for the host's PC to reconnect: the Run is saved, so it can't start yet,
    a free slot or not (WD-4 L-2a, taste r1 T1-2)."""
    SLOT = "slot"
    """Its turn waits for a free slot on the host's PC."""
    QUEUED = "queued"
    """Its turn is requested and not yet sent on."""
    RUNNING = "running"
    DONE = "done"
    CHECKS_FAILED = "checks_failed"
    """Done, and the checks it ran failed: the step did its job, and the Run goes on."""
    FAILED = "failed"
    CANCELLED = "cancelled"
    """Failed because a person cancelled its turn: its turn's ending says so in the same word."""
    SKIPPED = "skipped"
    DEFERRED = "deferred"
    """A review passed over that a later step takes up: the step that accepts the result
    reviews it there (ADR-0047, D3)."""


class WaitKind(StrEnum):
    APPROVAL = "approval"
    SLOT = "slot"


@dataclass(frozen=True, slots=True)
class FoldedStep:
    step_key: str
    progress: StepProgressState
    missing_inputs: tuple[str, ...]
    """Due, and the runner waits for a person to give these inputs (`PersonInputs`)."""
    deferred: bool = False
    """Skipped, and a later step takes its review up (`WorkflowOutline.takes_up_review`)."""
    cancelled: bool = False
    """Failed because a person cancelled its turn (`StepProgress.cancelled`)."""
    checks_failed: bool = False
    """Done, and a check report its current attempt recorded says `fail`. Never on a list line,
    which carries the current step only: a done step is not one."""

    @property
    def lacks_input(self) -> bool:
        return bool(self.missing_inputs)


@dataclass(frozen=True, slots=True)
class FoldedWorkflow:
    reference: str
    active: bool
    completed: bool
    completed_entry: int | None
    """The runner's `completed` event; `None` while not completed, or on a list line
    written before W-22's outcome (`thread_projection.PROJECTION_VERSION` 2)."""
    outcome: WorkflowOutcome


@dataclass(frozen=True, slots=True)
class FoldedStatus:
    """What the folded path says of the status, through entry `through_entry`."""

    through_entry: int
    state: ThreadState
    open_turn_id: str | None
    open_turn_step: str | None
    open_runs: Mapping[str, str | None]
    """Each open tool run an agent asked for → the step of its agent turn (W2-6)."""
    open_human_step: OpenHumanStep | None
    last_turn_failed: bool
    """The last finished turn failed, and no turn was requested since; an agent's own tool
    runs (`run_tool`) are no turn of the Thread's."""
    step_failed: bool
    """A step failed; one a person cancelled is no failure to look at (it reads cancelled)."""
    workflow: FoldedWorkflow | None
    current_step: FoldedStep | None
    """The step the Thread is at (`current_step`)."""

    def step_of(self, turn_id: str) -> str | None:
        """The step a waiting turn belongs to: the open turn's, or its agent turn's for a
        tool run it asked for, also after that agent turn ended."""
        if turn_id == self.open_turn_id:
            return self.open_turn_step
        return self.open_runs.get(turn_id)


@dataclass(frozen=True, slots=True)
class TurnWait:
    """An open turn that waits, as its record says: the open turn, or a tool run its agent
    asked for, which runs inside it (W2-6)."""

    kind: WaitKind
    turn_id: str
    request_entry: int
    since: datetime | None
    """When it started waiting for a slot; `None` for an approval."""
    approval: PendingToolApproval | None
    """The request the PC's connector holds, when it reports one (connector.md TA-6)."""


def folded_steps(
    view: PathView, outline: WorkflowOutline | None, person_inputs: PersonInputs
) -> tuple[FoldedStep, ...]:
    """The steps of the Workflow the path follows, in order, with their progress;
    `person_inputs`, as the runner decides with them."""
    if outline is None:
        return ()
    made = view.attempts_outputs()
    return tuple(
        FoldedStep(
            step_key=step.key,
            progress=progress.state,
            missing_inputs=tuple(sorted(person_inputs.get(step.key, ())))
            if progress.state is StepProgressState.DUE
            else (),
            deferred=progress.state is StepProgressState.SKIPPED
            and outline.takes_up_review(step.key),
            cancelled=progress.cancelled,
            checks_failed=progress.state is StepProgressState.DONE
            and _reports_a_failed_check(made.get(step.key, {}).values()),
        )
        for step in outline.steps
        if (progress := view.step_progress.get(step.key)) is not None
    )


def _reports_a_failed_check(outputs: Iterable[PartOutput]) -> bool:
    return any(check_report_status(output) == CheckStatus.FAILED for output in outputs)


def folded_status(
    view: PathView, steps: Sequence[FoldedStep], outline: WorkflowOutline | None
) -> FoldedStatus:
    """`steps`: `folded_steps` of the same view and `outline`."""
    open_turn = view.open_turn
    return FoldedStatus(
        through_entry=view.last_number,
        state=view.state,
        open_turn_id=open_turn.turn_id if open_turn is not None else None,
        open_turn_step=open_turn.step_key if open_turn is not None else None,
        open_runs={turn_id: run.step_key for turn_id, run in view.open_called_runs.items()},
        open_human_step=view.open_human_step,
        last_turn_failed=view.last_turn_outcome is TurnOutcome.FAILED,
        step_failed=any(
            progress.state is StepProgressState.FAILED and not progress.cancelled
            for progress in view.step_progress.values()
        ),
        workflow=(
            FoldedWorkflow(
                reference=view.workflow,
                active=view.workflow_active,
                completed=view.workflow_completed,
                completed_entry=view.completed_entry,
                outcome=workflow_outcome(outline.outcomes if outline is not None else None, view),
            )
            if view.workflow is not None
            else None
        ),
        current_step=current_step(view, steps),
    )


def current_step(view: PathView, steps: Sequence[FoldedStep]) -> FoldedStep | None:
    """The step the Thread is at, while its Workflow is active and not completed: the one its
    open turn runs, else the person step waiting for an answer, else the first failed one,
    else the first due one."""
    if not view.workflow_active or view.workflow_completed:
        return None
    by_key = {step.step_key: step for step in steps}
    for key in (
        view.open_turn.step_key if view.open_turn is not None else None,
        view.open_human_step.step_key if view.open_human_step is not None else None,
    ):
        if key is not None and key in by_key:
            return by_key[key]
    for wanted in (StepProgressState.FAILED, StepProgressState.DUE):
        found = next((step for step in steps if step.progress is wanted), None)
        if found is not None:
            return found
    return None


def display_status(
    folded: FoldedStatus,
    *,
    open_turn_state: TurnState | None,
    waits: Sequence[TurnWait],
    open_turn_on_server: bool = False,
) -> ThreadDisplayStatus:
    """Closed wins; then a tool waiting for its approval, live or saved; then a live Thread's
    open turn, waiting for a slot or working; then a person step waiting for its answer; then a
    saved Thread's open turn, offline; then an agent's tool run still going (`_rest_status`);
    then a failure to look at; else ready while its active Workflow isn't completed, done
    otherwise. `open_turn_state`: the open turn's record's state, `None` while it is written;
    `open_turn_on_server`: its record says the server runs it (a built-in tool, P-3), so it works
    on a saved Thread too."""
    if folded.state is ThreadState.CLOSED:
        return ThreadDisplayStatus.CLOSED
    if any(wait.kind is WaitKind.APPROVAL for wait in waits):
        return ThreadDisplayStatus.APPROVAL
    turn_open = folded.open_turn_id is not None and not (
        open_turn_state is not None and open_turn_state.is_final
    )
    if turn_open and (folded.state is ThreadState.LIVE or open_turn_on_server):
        own = frozenset(wait.kind for wait in waits if wait.turn_id == folded.open_turn_id)
        shown = turn_display_state(open_turn_state, own, host_offline=False)
        # Working once it runs; until then it waits, as its step says (the one turn rule).
        working = shown is StepDisplayState.RUNNING
        return ThreadDisplayStatus.WORKING if working else ThreadDisplayStatus.WAITING
    if folded.open_human_step is not None:
        return ThreadDisplayStatus.INPUT
    if turn_open:
        return ThreadDisplayStatus.OFFLINE
    return _rest_status(folded, waits)


def waited_on_status(status: ThreadDisplayStatus) -> ThreadDisplayStatus:
    """What a Run shows to a person whose review or result it waits on (`viewer_waits`): Input
    where it is ready, as it halts there for them (the orchestrator, 5 Nov 08:49, on Johannes's
    08:45 words: "when there is action to do, it halts the run anyways"; a send-back makes its
    producing step due on request); else its own status, Working staying Working."""
    return ThreadDisplayStatus.INPUT if status is ThreadDisplayStatus.READY else status


def _rest_status(folded: FoldedStatus, waits: Sequence[TurnWait]) -> ThreadDisplayStatus:
    """A Thread with no open turn or request. An agent's tool run may outlive its turn (on a
    timeout it goes on, Sol high r1): while one runs the Thread works, waits for a free slot, or
    on a saved Thread waits offline. Else a failure to look at, where a step a person cancelled
    is none (T3 Code shows no Failed for an interrupted turn); else ready while its active
    Workflow isn't completed, a person's to go on; else done."""
    if folded.open_runs:
        if folded.state is not ThreadState.LIVE:
            return ThreadDisplayStatus.OFFLINE
        waits_for_slot = any(
            wait.kind is WaitKind.SLOT and wait.turn_id in folded.open_runs for wait in waits
        )
        return ThreadDisplayStatus.WAITING if waits_for_slot else ThreadDisplayStatus.WORKING
    if folded.last_turn_failed or folded.step_failed:
        return ThreadDisplayStatus.FAILED
    workflow = folded.workflow
    going_on = workflow is not None and workflow.active and not workflow.completed
    return ThreadDisplayStatus.READY if going_on else ThreadDisplayStatus.DONE


_SETTLED: dict[StepProgressState, StepDisplayState] = {
    StepProgressState.NOT_DUE: StepDisplayState.UPCOMING,
    StepProgressState.DONE: StepDisplayState.DONE,
    StepProgressState.FAILED: StepDisplayState.FAILED,
    StepProgressState.SKIPPED: StepDisplayState.SKIPPED,
}


_ENDED: Final[Mapping[TurnOutcome, StepDisplayState]] = {
    TurnOutcome.COMPLETED: StepDisplayState.DONE,
    TurnOutcome.FAILED: StepDisplayState.FAILED,
    TurnOutcome.CANCELLED: StepDisplayState.CANCELLED,
}


def ended_display_state(outcome: TurnOutcome) -> StepDisplayState:
    """What a step's ended turn or tool run shows: its outcome, in the step's word for it."""
    return _ENDED[outcome]


def turn_wait_kinds(
    turn_id: str, waits: Sequence[TurnWait], asked: Collection[str] = ()
) -> frozenset[WaitKind]:
    """What one open turn waits for: its own waits, and the approval its own open tool runs
    wait for (`asked`, the `run_tool` runs it asked for), as a person has to act before it can go
    on (W-22 X02, TR-B1-01; Sol code review c1, C1-01). A run's slot stays the run's."""
    return frozenset(
        wait.kind
        for wait in waits
        if wait.turn_id == turn_id or (wait.turn_id in asked and wait.kind is WaitKind.APPROVAL)
    )


def turn_display_state(
    record_state: TurnState | None, waits: Collection[WaitKind], *, host_offline: bool
) -> StepDisplayState:
    """What one open turn shows: the one rule for a step's turns, the Run's open turn and the
    tool runs an agent asked for (WD-4 L-2a, D2-6). Its tool's approval first, as a person has
    to act; then the host's PC offline, which keeps it from starting, a free slot or not
    (taste r1 T1-2); then a free slot; then whether it was sent on. A record that already ended
    while the path still names the turn open (a cancel publishes before its result entry) reads
    as it ended, never running (Sol code review c1, C1-03), in the step's words for that
    ending. `record_state`: its record's, `None` while that is written."""
    if record_state is not None and record_state.is_final:
        return ended_display_state(TurnOutcome(record_state.value))
    if WaitKind.APPROVAL in waits:
        return StepDisplayState.APPROVAL
    if host_offline:
        return StepDisplayState.OFFLINE
    if WaitKind.SLOT in waits:
        return StepDisplayState.SLOT
    queued = record_state in {None, TurnState.QUEUED}
    return StepDisplayState.QUEUED if queued else StepDisplayState.RUNNING


def _settled_state(step: FoldedStep) -> StepDisplayState | None:
    """What a step no longer due or in progress shows: its progress, or the split of it a fact
    on the step names; `None` while it is due or in progress."""
    if step.deferred:
        return StepDisplayState.DEFERRED
    if step.cancelled:
        return StepDisplayState.CANCELLED
    if step.checks_failed:
        return StepDisplayState.CHECKS_FAILED
    return _SETTLED.get(step.progress)


def step_display_state(
    step: FoldedStep,
    folded: FoldedStatus,
    *,
    open_turn_state: TurnState | None,
    waits: Sequence[TurnWait],
    open_turn_on_server: bool = False,
) -> StepDisplayState:
    """A step in progress reads its own turns (`FoldedStatus.step_of`) by the one turn rule
    (`turn_display_state`): its open turn's record and what they wait for; else its person's
    answer. `open_turn_on_server`, as for `display_status`."""
    settled = _settled_state(step)
    if settled is not None:
        return settled
    if step.progress is StepProgressState.DUE:
        return StepDisplayState.NEEDS_INPUT if step.lacks_input else StepDisplayState.READY
    own = {wait.kind for wait in waits if folded.step_of(wait.turn_id) == step.step_key}
    turn_open = folded.open_turn_id is not None and step.step_key == folded.open_turn_step
    if own or turn_open:
        return turn_display_state(
            open_turn_state if turn_open else TurnState.RUNNING,
            own,
            host_offline=folded.state is ThreadState.SAVED
            and not (turn_open and open_turn_on_server),
        )
    human = folded.open_human_step
    if human is not None and human.step_key == step.step_key:
        return StepDisplayState.INPUT
    # The fold opens a turn or a request whenever a step moves into progress.
    return StepDisplayState.RUNNING


SETTLED_SHOWN: Final = frozenset(
    {
        StepDisplayState.DONE,
        StepDisplayState.CHECKS_FAILED,
        StepDisplayState.SKIPPED,
        StepDisplayState.DEFERRED,
    }
)


def group_display_state(inner: Sequence[StepDisplayState]) -> StepDisplayState:
    """A sub-workflow's steps taken together (P-14), in the Workflow's order: the group shows
    what its first step not yet settled shows, so a closed group says whether it runs,
    waits or failed, and one that stopped part way reads upcoming, never running (X08);
    `ProjectedGroup.settled_steps` says how far it got. Once all settled it says so when
    a step's checks failed, as its own chip is folded away; else it is done, or,
    when every step was passed over, deferred if each was deferred and skipped otherwise.
    `inner` is never empty."""
    first = next((state for state in inner if state not in SETTLED_SHOWN), None)
    if first is not None:
        return first
    for ran in (StepDisplayState.CHECKS_FAILED, StepDisplayState.DONE):
        if ran in inner:
            return ran
    deferred = all(state is StepDisplayState.DEFERRED for state in inner)
    return StepDisplayState.DEFERRED if deferred else StepDisplayState.SKIPPED
