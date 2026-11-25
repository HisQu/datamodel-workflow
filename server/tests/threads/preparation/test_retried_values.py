"""Spec: the #230/#231 review of 25 Nov, P2-04 (the orchestrator's brief; built provisionally,
awaiting acceptance). Try again on a failed step keeps the values its attempt ran with, also
after a reload drops the browser's draft: its plan shows them, and its run takes them over the
start's, as a value given since comes over them. Only the inputs a run's value fills take
them; once the step's attempt succeeds, its next run starts from the start's values again.
Pure, over synthetic logs; fictional values."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from dmw.kernel.ids import TurnId
from dmw.threads.domain.path_view import fold_path
from dmw.threads.preparation.turn_builder import TurnPlan
from dmw.threads.preparation.wiring_facts import run_given_values, wiring_facts
from dmw.threads.protocol.turns import TurnKind, TurnOutcome
from tests.threads.log_builder import OUTLINE, LogBuilder

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.preparation.turn_builder import SessionChooser


def _ran_with_eight(outcome: TurnOutcome) -> LogBuilder:
    """Started with 5 examples; the annotate step ran with 8 and ended with `outcome`."""
    log = LogBuilder().started(workflow=True, input_values={"annotate.examples": 5})
    log.attached()
    turn = TurnId.generate()
    log.finished(
        turn,
        log.requested(turn, step_key="annotate", input_values={"examples": 8}),
        outcome=outcome,
    )
    return log


def _view(log: LogBuilder) -> PathView:
    return fold_path(log.entries, OUTLINE, first_own_number=1)


def _retry() -> TurnPlan:
    async def no_session(*_: object) -> object:
        raise AssertionError

    return TurnPlan(
        turn_id=str(TurnId.generate()),
        turn_kind=TurnKind.STEP,
        step_key="annotate",
        step=None,
        covers=(),
        input_entries={},
        requested_by=None,
        choose_session=cast("SessionChooser", no_session),
    )


def test_a_failed_steps_plan_and_retry_take_the_values_its_attempt_ran_with() -> None:
    view = _view(_ran_with_eight(TurnOutcome.FAILED))

    assert wiring_facts(view).values["annotate.examples"] == 8
    assert run_given_values(view, _retry(), frozenset({"examples"})) == {"examples": 8}


def test_a_retry_takes_them_only_for_inputs_a_runs_value_fills() -> None:
    view = _view(_ran_with_eight(TurnOutcome.FAILED))

    assert run_given_values(view, _retry(), frozenset()) == {"examples": 5}


def test_after_a_successful_attempt_the_next_run_starts_from_the_starts_values() -> None:
    view = _view(_ran_with_eight(TurnOutcome.COMPLETED))

    assert view.retried_values("annotate") == {}
    assert wiring_facts(view).values["annotate.examples"] == 5
    assert run_given_values(view, _retry(), frozenset({"examples"})) == {"examples": 5}
