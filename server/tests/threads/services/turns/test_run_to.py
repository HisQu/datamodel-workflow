"""Spec: decisions-frontend.md F100, "run the workflow to this step", as a notebook's "run to
here". While the host runs the Workflow to a step, every step up to it starts by itself, also
one that starts on request; the run ends once that step is done or skipped and stops there:
the next step waits to be run, even one that starts by itself. Pure, over synthetic logs;
fictional IDs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.ids import TurnId
from dmw.threads.domain.entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import NoDecision, RequestAgentTurn, RequestHumanStep, decide
from dmw.threads.protocol.turns import TurnKind
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView


def _view(log: LogBuilder) -> PathView:
    return fold_path(log.entries, OUTLINE, first_own_number=1)


def _run_to(log: LogBuilder, step_key: str | None) -> None:
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event", event=WorkflowEventKind.RUN_TO, step_key=step_key, workflow=None
        )
    )


def _reviewed() -> LogBuilder:
    """Annotate done and its review answered: `propose`, which starts on request, is due."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    log.answered(log.human_step("review"))
    return log


def test_a_step_on_request_waits_until_someone_starts_it() -> None:
    assert decide(_view(_reviewed()), OUTLINE, serves_participants=False) == NoDecision()


def test_running_to_a_step_starts_the_steps_on_request_up_to_it() -> None:
    log = _reviewed()
    _run_to(log, "propose")

    decision = decide(_view(log), OUTLINE, serves_participants=False)

    assert isinstance(decision, RequestAgentTurn)
    assert (decision.turn_kind, decision.step_key) == (TurnKind.STEP, "propose")


def test_the_run_ends_at_its_step_and_starts_nothing_after_it() -> None:
    log = LogBuilder().started(workflow=True)
    log.attached()
    _run_to(log, "review")
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    assert _view(log).run_to == "review"

    log.answered(log.human_step("review"))
    view = _view(log)

    assert view.run_to is None
    assert decide(view, OUTLINE, serves_participants=False) == NoDecision()


def test_stopping_the_run_leaves_the_step_on_request_waiting() -> None:
    log = _reviewed()
    _run_to(log, "propose")
    _run_to(log, None)

    view = _view(log)

    assert view.run_to is None
    assert decide(view, OUTLINE, serves_participants=False) == NoDecision()


def _annotated(*, run_to: str | None) -> LogBuilder:
    """Annotate done; the review after it starts by itself unless a run stopped before it."""
    log = LogBuilder().started(workflow=True)
    log.attached()
    if run_to is not None:
        _run_to(log, run_to)
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="annotate"))
    return log


def test_a_run_to_a_step_stops_before_the_step_after_it_even_one_that_starts_by_itself() -> None:
    view = _view(_annotated(run_to="annotate"))

    assert view.step_progress["review"].state is StepProgressState.DUE
    assert decide(view, OUTLINE, serves_participants=False) == NoDecision()


def test_without_a_run_to_a_step_the_next_step_starts_by_itself_as_declared() -> None:
    assert decide(_view(_annotated(run_to=None)), OUTLINE, serves_participants=False) == (
        RequestHumanStep(step_key="review", candidate="step:review")
    )
