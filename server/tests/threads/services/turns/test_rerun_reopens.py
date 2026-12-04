"""Spec: threads.md, As built: fork continuation and reruns (D22 (1), engine audit E-02). A
rerun reopens the steps after it, so the review asks again by itself; it clears the
Workflow's completion until every step is done again, and batch observation sees the
running or failed work. Pure, over synthetic logs; fictional IDs."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId
from dmw.threads.batches.domain.observation import ChildStatus, observe_child
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_types import NO_PERSON_INPUTS
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import COMPLETE_WORKFLOW, NoDecision, RequestHumanStep, decide
from dmw.threads.protocol.turns import TurnOutcome
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView

DONE: Final = StepProgressState.DONE
NOT_DUE: Final = StepProgressState.NOT_DUE


def _view(log: LogBuilder) -> PathView:
    return fold_path(log.entries, OUTLINE, first_own_number=1)


def _states(view: PathView) -> dict[str, StepProgressState]:
    return {key: progress.state for key, progress in view.step_progress.items()}


def _annotate(log: LogBuilder, outcome: TurnOutcome = TurnOutcome.COMPLETED) -> None:
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"), outcome=outcome)


def _completed() -> LogBuilder:
    """Every step done and the Workflow recorded as completed."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    _annotate(log)
    log.answered(log.human_step("review"))
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="propose"))
    log.completed()
    return log


def test_rerunning_the_agent_step_after_its_review_asks_for_the_review_again() -> None:
    """D22 (1): the review was answered; the rerun's output gets a review of its own."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    _annotate(log)
    log.answered(log.human_step("review"))
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")

    reopened = _view(log)
    assert _states(reopened) == {
        "annotate": StepProgressState.IN_PROGRESS,
        "review": NOT_DUE,
        "propose": NOT_DUE,
    }

    log.finished(turn, request)
    view = _view(log)
    assert view.step_progress["review"].state is StepProgressState.DUE
    assert decide(view, OUTLINE, NO_PERSON_INPUTS, serves_participants=False) == RequestHumanStep(
        step_key="review", candidate="step:review"
    )


def test_a_rerun_clears_completion_until_every_step_is_done_again() -> None:
    log = _completed()
    assert _view(log).workflow_completed
    turn = TurnId.generate()
    request = log.requested(turn, step_key="propose")

    running = _view(log)
    assert not running.workflow_completed
    assert isinstance(
        decide(running, OUTLINE, NO_PERSON_INPUTS, serves_participants=False), NoDecision
    )

    log.finished(turn, request)
    assert (
        decide(_view(log), OUTLINE, NO_PERSON_INPUTS, serves_participants=False)
        == COMPLETE_WORKFLOW
    )
    log.completed()
    assert _view(log).workflow_completed


def test_a_waiting_review_is_superseded_by_a_rerun_and_asked_again() -> None:
    """RF-03 (review reproduction): an answer to the request that showed the older output
    settles nothing, whether it comes while the rerun runs or after it; the review is asked
    again once the rerun finishes."""
    for answered_while_running in (True, False):
        log = LogBuilder().started(workflow=True)
        log.attached()
        _annotate(log)
        waiting = log.human_step("review")
        turn = TurnId.generate()
        request = log.requested(turn, step_key="annotate", supersedes=waiting)
        if answered_while_running:
            log.answered(waiting)
        log.finished(turn, request)
        if not answered_while_running:
            log.answered(waiting)

        view = _view(log)

        assert _states(view) == {
            "annotate": DONE,
            "review": StepProgressState.DUE,
            "propose": NOT_DUE,
        }
        assert view.open_human_step is None
        assert view.superseded_requests == frozenset({waiting})
        assert decide(
            view, OUTLINE, NO_PERSON_INPUTS, serves_participants=False
        ) == RequestHumanStep(step_key="review", candidate="step:review")


def test_a_rerun_must_supersede_the_waiting_request_it_names() -> None:
    log = LogBuilder().started(workflow=True)
    _annotate(log)
    waiting = log.human_step("review")
    log.requested(TurnId.generate(), step_key="annotate", supersedes=waiting + 1)

    with pytest.raises(DmwError) as defect:
        _view(log)
    assert defect.value.code is ErrorCode.THREAD_LOG_INVALID


def test_a_log_written_before_supersession_keeps_the_waiting_request() -> None:
    """Older logs ran the agent step again without a `superseded` event; they fold as
    they did: the request keeps waiting."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    _annotate(log)
    waiting = log.human_step("review")
    _annotate(log)

    view = _view(log)

    assert view.step_progress["review"].state is StepProgressState.IN_PROGRESS
    assert view.open_human_step is not None
    assert view.open_human_step.request_entry == waiting


def test_batch_observation_sees_a_rerun_running_and_failing_after_completion() -> None:
    """Also with a completion flag still set, as an older fold left it: active and failed
    work come first."""
    log = _completed()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate")
    for view in (_view(log), replace(_view(log), completed_entry=log.entries[-1].number)):
        assert (
            observe_child(view, OUTLINE, NO_PERSON_INPUTS, log.entries).status
            is ChildStatus.RUNNING
        )

    log.finished(turn, request, outcome=TurnOutcome.FAILED)
    for view in (_view(log), replace(_view(log), completed_entry=log.entries[-1].number)):
        failed = observe_child(view, OUTLINE, NO_PERSON_INPUTS, log.entries)
        assert failed.status is ChildStatus.FAILED
        assert failed.problem is not None
        assert failed.problem.step_key == "annotate"


def test_batch_observation_reports_a_completed_child_done() -> None:
    log = _completed()
    assert (
        observe_child(_view(log), OUTLINE, NO_PERSON_INPUTS, log.entries).status is ChildStatus.DONE
    )


def test_batch_observation_puts_a_waiting_human_step_before_a_legacy_completion() -> None:
    """Defence in depth: a view still marked completed while a human step waits, as an
    inconsistent older log could leave it, waits for the person, not done."""
    log = _completed()
    log.human_step("review")
    stale = replace(_view(log), completed_entry=log.entries[-1].number)
    assert (
        observe_child(stale, OUTLINE, NO_PERSON_INPUTS, log.entries).status
        is ChildStatus.WAITING_FOR_HUMAN
    )
