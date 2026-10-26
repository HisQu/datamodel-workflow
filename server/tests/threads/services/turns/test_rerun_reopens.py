"""Spec: threads.md, As built: fork continuation and reruns (D22 (1), engine audit E-02). A
rerun reopens the steps after it, so the review asks again by itself; it clears the
Workflow's completion until every step is done again, and batch observation sees the
running or failed work. Pure, over synthetic logs; fictional IDs."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.kernel.ids import TurnId
from dmw.threads.batches.domain.observation import ChildStatus, observe_child
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import CompleteWorkflow, NoDecision, RequestHumanStep, decide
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
    assert decide(view, OUTLINE) == RequestHumanStep(step_key="review", candidate="step:review")


def test_a_rerun_clears_completion_until_every_step_is_done_again() -> None:
    log = _completed()
    assert _view(log).workflow_completed
    turn = TurnId.generate()
    request = log.requested(turn, step_key="propose")

    running = _view(log)
    assert not running.workflow_completed
    assert isinstance(decide(running, OUTLINE), NoDecision)

    log.finished(turn, request)
    assert isinstance(decide(_view(log), OUTLINE), CompleteWorkflow)
    log.completed()
    assert _view(log).workflow_completed


def test_a_human_step_waiting_for_its_answer_keeps_waiting_when_an_earlier_step_reruns() -> None:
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
    for view in (_view(log), replace(_view(log), workflow_completed=True)):
        assert observe_child(view, OUTLINE, log.entries).status is ChildStatus.RUNNING

    log.finished(turn, request, outcome=TurnOutcome.FAILED)
    for view in (_view(log), replace(_view(log), workflow_completed=True)):
        failed = observe_child(view, OUTLINE, log.entries)
        assert failed.status is ChildStatus.FAILED
        assert failed.problem is not None
        assert failed.problem.step_key == "annotate"


def test_batch_observation_reports_a_completed_child_done() -> None:
    log = _completed()
    assert observe_child(_view(log), OUTLINE, log.entries).status is ChildStatus.DONE
