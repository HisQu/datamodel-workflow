"""Spec: W2-6. A tool run without a step moves no step. The agent's `run_tool` run is part of
its agent turn: it opens no turn of its own, and a fork does not carry an unfinished one,
which finishes on its parent's path. A participant's run is the Thread's open turn until
it finishes. Pure, over synthetic logs; fictional IDs."""

from __future__ import annotations

from dmw.kernel.ids import TurnId
from dmw.threads.domain.path_types import CalledRun
from dmw.threads.domain.path_view import fold_path
from tests.threads.log_builder import OUTLINE, LogBuilder
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished


def test_the_agents_run_stays_inside_its_turn_and_a_fork_does_not_carry_it() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    agent_turn, run = TurnId.generate(), TurnId.generate()
    agent_request = log.requested(agent_turn, step_key="annotate")
    run_request = log.appended(
        built_in_tool_request(
            run, step_key=None, based_on_entry=agent_request, called_in=agent_turn
        )
    )

    running = fold_path(log.entries, OUTLINE, first_own_number=1)
    log.finished(agent_turn, agent_request)
    log.forked(f"{log.thread_id}#{log.entries[-1].number}")
    forked = fold_path(log.entries, OUTLINE, first_own_number=1)

    assert running.open_turn is not None
    assert running.open_turn.turn_id == str(agent_turn), "the run opened no turn"
    assert dict(running.open_called_runs) == {
        str(run): CalledRun(request_entry=run_request, step_key="annotate")
    }, "the run belongs to its agent turn's step"
    assert not forked.open_called_runs
    # WD-4 L-2a, L2-C2 (Sol code review c1, C1-02): the branch keeps it in the retained
    # attempt's history, left open on the parent's path, never active here.
    (left,) = forked.tool_calls
    assert (left.turn_id, left.left_open, left.finished_entry) == (str(run), True, None)
    assert forked.attempts_calls() == {"annotate": [left]}


def test_a_participants_run_is_the_open_turn_and_moves_no_step() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    before = fold_path(log.entries, OUTLINE, first_own_number=1).step_progress
    run = TurnId.generate()
    request = log.appended(
        built_in_tool_request(run, step_key=None, based_on_entry=log.entries[-1].number)
    )

    running = fold_path(log.entries, OUTLINE, first_own_number=1)
    log.appended(tool_turn_finished(run, request))
    finished = fold_path(log.entries, OUTLINE, first_own_number=1)

    assert running.open_turn is not None
    assert running.open_turn.turn_id == str(run)
    assert finished.open_turn is None
    assert finished.step_progress == before
