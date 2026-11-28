"""Spec: W-22 (the product lead's brief, 30 Oct; the W-22 map's witnesses X02-X06, X11). One
display status and one display state per step, decided by module C from the folded path and
the open turns' records, so the Thread list, its page and its live state agree. Pure, over
synthetic logs; fictional IDs and texts."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from dmw.kernel.ids import ChangeSetId, TurnId
from dmw.threads.domain.lifecycles import StepProgressState, TurnState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.status_projection import thread_projection
from dmw.threads.domain.thread_status import (
    FoldedStatus,
    FoldedStep,
    StepDisplayState,
    ThreadDisplayStatus,
    TurnWait,
    WaitKind,
    display_status,
    folded_status,
    folded_steps,
    group_display_state,
    step_display_state,
    turn_display_state,
    turn_wait_kinds,
)
from dmw.threads.domain.turn_entries import ChangeSetResult
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.protocol.turns import TurnOutcome
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PersonInputs, WorkflowOutline

SINCE = datetime(2026, 10, 30, 9, tzinfo=UTC)


def _status(
    log: LogBuilder,
    outline: WorkflowOutline | None = OUTLINE,
    person_inputs: PersonInputs = NO_PERSON_INPUTS,
) -> tuple[FoldedStatus, dict[str, FoldedStep]]:
    view = fold_path(log.entries, outline, first_own_number=1)
    steps = folded_steps(view, outline, person_inputs)
    return folded_status(view, steps, outline), {step.step_key: step for step in steps}


def _approval(turn_id: TurnId, request_entry: int) -> TurnWait:
    return TurnWait(
        kind=WaitKind.APPROVAL,
        turn_id=str(turn_id),
        request_entry=request_entry,
        since=None,
        approval=None,
    )


def test_an_approval_of_the_agents_tool_run_is_the_threads_and_its_steps_wait() -> None:
    """X02: the agent turn runs, its `run_tool` run waits for its tool's approval."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    agent, run = TurnId.generate(), TurnId.generate()
    request = log.requested(agent, step_key="annotate")
    run_request = log.appended(
        built_in_tool_request(run, step_key=None, based_on_entry=request, called_in=agent)
    )
    folded, steps = _status(log)
    waits = [_approval(run, run_request)]

    status = display_status(folded, open_turn_state=TurnState.RUNNING, waits=waits)
    step = step_display_state(
        steps["annotate"], folded, open_turn_state=TurnState.RUNNING, waits=waits
    )

    assert status is ThreadDisplayStatus.APPROVAL
    assert step is StepDisplayState.APPROVAL
    assert folded.current_step == steps["annotate"]


def test_a_tool_runs_wait_stays_with_the_step_of_its_agent_turn() -> None:
    """Sol round 3, S5 and S6: a run left waiting by an earlier agent turn does not mark the
    step running now; a run waiting for a free slot marks its own agent's step."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    agent, run = TurnId.generate(), TurnId.generate()
    request = log.requested(agent, step_key="annotate")
    run_request = log.appended(
        built_in_tool_request(run, step_key=None, based_on_entry=request, called_in=agent)
    )
    slot = TurnWait(
        kind=WaitKind.SLOT, turn_id=str(run), request_entry=run_request, since=SINCE, approval=None
    )
    running, steps = _status(log)
    assert (
        step_display_state(
            steps["annotate"], running, open_turn_state=TurnState.RUNNING, waits=[slot]
        )
        is StepDisplayState.SLOT
    )
    assert display_status(running, open_turn_state=TurnState.RUNNING, waits=[slot]) is (
        ThreadDisplayStatus.WORKING
    ), "the Thread waits for a slot only when its open turn does"

    log.finished(agent, request)
    log.answered(log.human_step("review"))
    later = TurnId.generate()
    log.requested(later, step_key="propose")
    folded, steps = _status(log)
    waits = [_approval(run, run_request)]

    assert folded.step_of(str(run)) == "annotate"
    assert (
        step_display_state(steps["propose"], folded, open_turn_state=TurnState.RUNNING, waits=waits)
        is StepDisplayState.RUNNING
    )
    assert display_status(folded, open_turn_state=TurnState.RUNNING, waits=waits) is (
        ThreadDisplayStatus.APPROVAL
    ), "a person still has to approve the run"


def test_a_failed_last_turn_stays_failed_however_many_messages_follow() -> None:
    """X03: the failure is the fold's, not a scan of the entries a page holds."""
    log = LogBuilder().started(workflow=False)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=None), outcome=TurnOutcome.FAILED)
    for number in range(120):
        log.message(f"A fictional note {number}.")
    folded, _ = _status(log, outline=None)

    assert display_status(folded, open_turn_state=None, waits=()) is ThreadDisplayStatus.FAILED


def test_a_failed_tool_run_of_the_agent_is_no_failed_turn_of_the_thread() -> None:
    """X04: the agent's turn goes on after its `run_tool` run failed."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    agent, run = TurnId.generate(), TurnId.generate()
    request = log.requested(agent, step_key="annotate")
    run_request = log.appended(
        built_in_tool_request(run, step_key=None, based_on_entry=request, called_in=agent)
    )
    log.appended(
        tool_turn_finished(run, run_request).model_copy(update={"outcome": TurnOutcome.FAILED})
    )
    folded, _ = _status(log)

    assert not folded.last_turn_failed
    status = display_status(folded, open_turn_state=TurnState.RUNNING, waits=())
    assert status is ThreadDisplayStatus.WORKING


def test_leaving_the_workflow_keeps_the_waiting_person_request() -> None:
    """X05, W22-D2 (provisional): C's rule stands; list and page both say Input."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    waiting = log.human_step("review")
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event", event=WorkflowEventKind.LEFT, step_key=None, workflow=None
        )
    )
    folded, _ = _status(log)

    assert folded.open_human_step is not None
    assert folded.open_human_step.request_entry == waiting
    assert folded.workflow is not None
    assert not folded.workflow.active
    assert folded.current_step is None
    assert display_status(folded, open_turn_state=None, waits=()) is ThreadDisplayStatus.INPUT


def test_a_waiting_review_names_the_change_set_it_decides() -> None:
    """Sol r2 R1 on P3 (batch 73): the Run's open person step names the change set it decides,
    read from the request's own change-set input, so a list matches a review by that change set,
    never by a step key another Workflow may use too. Any other request decides none."""
    change_set = ChangeSetResult(
        output_kind="change_set", change_set_id=str(ChangeSetId.generate()), head="a" * 40
    )
    reviewing = LogBuilder().started(workflow=True)
    reviewing.attached()
    reviewing.change_set_review("review", change_set)
    asking = LogBuilder().started(workflow=True)
    asking.attached()
    asking.human_step("review")

    decided = []
    for log in (reviewing, asking):
        folded, _ = _status(log)
        projection = thread_projection(
            folded, revision=1, open_turn_state=None, waits=(), open_turn_on_server=False
        )
        assert projection.open_human_step is not None
        decided.append(projection.open_human_step.change_set_id)
    assert decided == [change_set.change_set_id, None]


def test_a_person_step_waiting_for_its_answer_reads_input_not_running() -> None:
    """X06: in progress with no turn; the graph and the Thread read the same value."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.human_step("review")
    folded, steps = _status(log)

    assert steps["review"].progress is StepProgressState.IN_PROGRESS
    state = step_display_state(steps["review"], folded, open_turn_state=None, waits=())
    assert state is StepDisplayState.INPUT
    assert folded.current_step == steps["review"]


def test_a_completed_turn_without_its_required_output_fails_its_step() -> None:
    """X11 (TR-b-10): the transport completed; the step failed, so the Thread shows Failed."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate", required=True))
    folded, steps = _status(log)

    assert step_display_state(steps["annotate"], folded, open_turn_state=None, waits=()) is (
        StepDisplayState.FAILED
    )
    assert display_status(folded, open_turn_state=None, waits=()) is ThreadDisplayStatus.FAILED


def test_a_step_a_person_cancelled_reads_cancelled_and_its_run_no_failure() -> None:
    """run-view-polish, fault 1 (28 Nov image review): the step said Failed, its turn Cancelled.
    The step reads cancelled and its Run no failure; it reruns as a failed step, which clears it."""
    log = LogBuilder().started(workflow=True)
    log.attached()

    def ends(outcome: TurnOutcome) -> tuple[object, object, object]:
        turn = TurnId.generate()
        log.finished(turn, log.requested(turn, step_key="annotate"), outcome=outcome)
        folded, steps = _status(log)
        step = steps["annotate"]
        shown = step_display_state(step, folded, open_turn_state=None, waits=())
        return step.progress, shown, display_status(folded, open_turn_state=None, waits=())

    cancelled = (StepProgressState.FAILED, StepDisplayState.CANCELLED, ThreadDisplayStatus.READY)
    assert ends(TurnOutcome.CANCELLED) == cancelled
    assert ends(TurnOutcome.FAILED)[1:] == (StepDisplayState.FAILED, ThreadDisplayStatus.FAILED)


def test_the_open_turn_reads_slot_queued_or_running_by_its_record() -> None:
    """run-view-polish, fault 2: a Run whose turn has not started waits, as its step says."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    folded, steps = _status(log)
    slot = TurnWait(
        kind=WaitKind.SLOT, turn_id=str(turn), request_entry=request, since=SINCE, approval=None
    )

    def read(state: TurnState | None, waits: tuple[TurnWait, ...] = ()) -> tuple[object, object]:
        return (
            display_status(folded, open_turn_state=state, waits=waits),
            step_display_state(steps["annotate"], folded, open_turn_state=state, waits=waits),
        )

    assert read(TurnState.QUEUED, (slot,)) == (ThreadDisplayStatus.WAITING, StepDisplayState.SLOT)
    assert read(None) == (ThreadDisplayStatus.WAITING, StepDisplayState.QUEUED)
    assert read(TurnState.QUEUED) == (ThreadDisplayStatus.WAITING, StepDisplayState.QUEUED)
    assert read(TurnState.RUNNING) == (ThreadDisplayStatus.WORKING, StepDisplayState.RUNNING)


def test_the_host_offline_comes_before_a_free_slot_and_an_approval_before_both() -> None:
    """WD-4 L-2a, taste r1 T1-2 (built provisionally): C states one cause for a waiting turn.
    The Run saved because the host's PC went offline, its turn can't start, a free slot or
    not; the Run and its step say Offline, its connection is no status (Johannes, 4 Nov 09:28,
    accepted 09:41 and 09:43). An approval still comes first, as a person has to act."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    log.went_offline()
    folded, steps = _status(log)
    slot = TurnWait(
        kind=WaitKind.SLOT, turn_id=str(turn), request_entry=request, since=SINCE, approval=None
    )

    def step(state: TurnState | None, waits: tuple[TurnWait, ...]) -> StepDisplayState:
        return step_display_state(steps["annotate"], folded, open_turn_state=state, waits=waits)

    assert step(TurnState.QUEUED, (slot,)) is StepDisplayState.OFFLINE
    assert step(None, ()) is StepDisplayState.OFFLINE
    assert display_status(folded, open_turn_state=TurnState.QUEUED, waits=(slot,)) is (
        ThreadDisplayStatus.OFFLINE
    )
    assert step(TurnState.QUEUED, (_approval(turn, request),)) is StepDisplayState.APPROVAL


def test_a_built_in_tool_works_on_the_server_while_the_run_has_no_pc() -> None:
    """Package run-needs-honest, Sol r1 finding 2: the server runs a built-in tool (P-3), so a
    saved Run's open turn of one works; only a turn on the host's PC waits for it offline."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    log.appended(built_in_tool_request(turn, step_key="annotate", based_on_entry=1))
    folded, steps = _status(log)

    def shown(*, on_server: bool) -> tuple[ThreadDisplayStatus, StepDisplayState]:
        state = TurnState.DISPATCHED
        return (
            display_status(folded, open_turn_state=state, waits=(), open_turn_on_server=on_server),
            step_display_state(
                steps["annotate"],
                folded,
                open_turn_state=state,
                waits=(),
                open_turn_on_server=on_server,
            ),
        )

    assert shown(on_server=True) == (ThreadDisplayStatus.WORKING, StepDisplayState.RUNNING)
    assert shown(on_server=False) == (ThreadDisplayStatus.OFFLINE, StepDisplayState.OFFLINE)


def test_a_run_says_its_progress_never_its_connection() -> None:
    """Johannes, 4 Nov 09:28: "what means verbunden ... i feel like some spillover has happened";
    accepted 09:41 ("ok accepted true") and 09:43 ("Yes"): C decides when a Run is done, and a
    Workflow that waits for a person to go on is no more "live" than "saved". Done: its Workflow
    completed, or, outside one, nothing runs, waits or failed (T3 Code's Completed). Ready: its
    Workflow's next step waits for a person to start it or give its inputs."""
    free = LogBuilder().started(workflow=False)
    turn = TurnId.generate()
    free.finished(turn, free.requested(turn, step_key=None))
    saved_free, _ = _status(free, outline=None)
    free.attached()
    live_free, _ = _status(free, outline=None)
    flow = LogBuilder().started(workflow=True)
    flow.attached()
    going_on, _ = _status(flow)
    flow.completed()
    completed, _ = _status(flow)

    def status(folded: FoldedStatus) -> ThreadDisplayStatus:
        return display_status(folded, open_turn_state=None, waits=())

    assert (status(saved_free), status(live_free)) == (ThreadDisplayStatus.DONE,) * 2
    assert status(going_on) is ThreadDisplayStatus.READY
    assert status(completed) is ThreadDisplayStatus.DONE


def test_a_tool_run_its_agent_left_running_keeps_the_run_from_done() -> None:
    """Sol high r1, finding 2: an agent's `run_tool` may outlive its turn (on a timeout the run
    goes on, `mcp_calls/tool_runs.py`). While it runs the Run works, on a saved Run it waits
    offline; it is not done (4 Nov, accepted 09:41 and 09:43)."""
    log = LogBuilder().started(workflow=False)
    log.attached()
    agent, run = TurnId.generate(), TurnId.generate()
    request = log.requested(agent, step_key=None)
    log.appended(built_in_tool_request(run, step_key=None, based_on_entry=request, called_in=agent))
    log.finished(agent, request)
    live, _ = _status(log, outline=None)
    log.went_offline()
    saved, _ = _status(log, outline=None)

    assert str(run) in live.open_runs, "the run outlived its agent's turn"
    assert display_status(live, open_turn_state=None, waits=()) is ThreadDisplayStatus.WORKING
    assert display_status(saved, open_turn_state=None, waits=()) is ThreadDisplayStatus.OFFLINE


def test_one_rule_names_every_open_turn_a_step_its_run_and_an_agents_tool_run() -> None:
    """WD-4 L-2a, D2-6: the Run's open turn and an agent's tool runs read by the same rule as a
    step's turn, from their record and waits."""
    assert turn_display_state(None, (), host_offline=False) is StepDisplayState.QUEUED
    assert turn_display_state(TurnState.DISPATCHED, (), host_offline=False) is (
        StepDisplayState.RUNNING
    )
    assert turn_display_state(TurnState.QUEUED, {WaitKind.SLOT}, host_offline=False) is (
        StepDisplayState.SLOT
    )
    assert turn_display_state(TurnState.QUEUED, {WaitKind.SLOT}, host_offline=True) is (
        StepDisplayState.OFFLINE
    )


def test_a_record_that_ended_before_its_result_reads_as_it_ended_never_running() -> None:
    """Sol code review c1, C1-03: a cancel publishes the state before its result entry; the
    turn, still open on the path, reads cancelled as its step then does."""
    assert turn_display_state(TurnState.CANCELLED, (), host_offline=False) is (
        StepDisplayState.CANCELLED
    )
    assert turn_display_state(TurnState.FAILED, (), host_offline=True) is StepDisplayState.FAILED
    assert turn_display_state(TurnState.COMPLETED, (), host_offline=False) is (
        StepDisplayState.DONE
    )


def test_an_open_agent_turn_waits_for_its_own_tool_runs_approval_not_their_slot() -> None:
    """Sol code review c1, C1-01 (W-22 X02): a person has to approve the run before the agent
    goes on; a run's free slot stays the run's."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    agent, run = TurnId.generate(), TurnId.generate()
    request = log.requested(agent, step_key="annotate")
    run_request = log.appended(
        built_in_tool_request(run, step_key=None, based_on_entry=request, called_in=agent)
    )
    view = fold_path(log.entries, OUTLINE, first_own_number=1)
    asked = view.open_calls_of(request)
    slot = TurnWait(
        kind=WaitKind.SLOT, turn_id=str(run), request_entry=run_request, since=SINCE, approval=None
    )

    assert asked == {str(run)}
    assert turn_wait_kinds(str(agent), [_approval(run, run_request)], asked) == {WaitKind.APPROVAL}
    assert turn_wait_kinds(str(agent), [slot], asked) == frozenset()
    assert turn_wait_kinds(str(agent), [_approval(run, run_request)]) == frozenset()


def test_closed_wins_a_saved_thread_does_not_work_and_input_comes_before_a_failure() -> None:
    """The precedence the web app's status fold had (`threadStatus.ts`, before W-22)."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=None), outcome=TurnOutcome.FAILED)
    log.human_step("review")
    waiting, _ = _status(log)
    open_turn = TurnId.generate()
    log.requested(open_turn, step_key=None)
    saved, _ = _status(log)
    log.closed()
    closed, _ = _status(log)

    assert display_status(waiting, open_turn_state=None, waits=()) is ThreadDisplayStatus.INPUT
    assert display_status(saved, open_turn_state=TurnState.RUNNING, waits=()) is (
        ThreadDisplayStatus.INPUT
    ), "only a live Thread works"
    assert display_status(closed, open_turn_state=None, waits=()) is ThreadDisplayStatus.CLOSED


def test_a_due_step_needs_input_until_a_person_gives_it() -> None:
    """The runner's own rule (`PersonInputs`): it does not start by itself."""
    log = LogBuilder().started(workflow=True)
    folded, steps = _status(log, person_inputs={"annotate": frozenset({"topic"})})

    assert steps["annotate"].missing_inputs == ("topic",), "it names what a person gives"
    assert not _status(log, person_inputs={"annotate": frozenset()})[1]["annotate"].lacks_input
    state = step_display_state(steps["annotate"], folded, open_turn_state=None, waits=())
    assert state is StepDisplayState.NEEDS_INPUT
    assert step_display_state(steps["review"], folded, open_turn_state=None, waits=()) is (
        StepDisplayState.UPCOMING
    )


def test_a_review_the_acceptance_of_its_result_takes_up_reads_deferred_not_skipped() -> None:
    """ADR-0047, D3 (built provisionally, awaiting acceptance): a review passed over, by a
    batch's "review at the end" or a person, is taken up where its result is accepted, so it
    reads deferred. A review whose result no later step accepts (none follows, or the one
    that follows accepts another step's result, reading this one only as context) still
    reads skipped, as any other skipped step does. The stored `skipped` event is the same
    for both. Sol r1 S1, r2 S1. As the library's extraction Workflow binds it, acceptance
    may read the review's own result: it takes the review up all the same (walk of 19 Nov)."""
    review = replace(OUTLINE.steps[1], reviews=("annotate", "result"))
    other = replace(OUTLINE.steps[0], key="other")

    def accepting(bound: str) -> WorkflowOutline:
        accept = replace(
            OUTLINE.steps[2],
            key="accept",
            kind="human",
            decides_results=True,
            decides=(bound, "result"),
            input_bindings={"result": (bound, "result"), "context": ("annotate", "result")},
        )
        return replace(OUTLINE, steps=(OUTLINE.steps[0], review, other, accept))

    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.skipped("review")

    for outline, shown in (
        (accepting("annotate"), StepDisplayState.DEFERRED),
        (accepting("review"), StepDisplayState.DEFERRED),
        (accepting("other"), StepDisplayState.SKIPPED),
        (replace(OUTLINE, steps=(OUTLINE.steps[0], review)), StepDisplayState.SKIPPED),
    ):
        folded, steps = _status(log, outline)
        assert step_display_state(steps["review"], folded, open_turn_state=None, waits=()) is (
            shown
        )


def test_a_group_passed_over_whole_reads_as_passed_over_never_done() -> None:
    """Sol r1 S3: a sub-workflow whose steps were all passed over says so; only a deferred
    review in it doesn't make it done."""
    deferred, skipped = StepDisplayState.DEFERRED, StepDisplayState.SKIPPED
    assert group_display_state([deferred]) is deferred
    assert group_display_state([skipped, deferred]) is skipped
    assert group_display_state([StepDisplayState.DONE, deferred]) is StepDisplayState.DONE
