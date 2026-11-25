"""Spec: Try again keeps the failed attempt's values (the retry-basis package contract R-1,
R-2 and R-4, the orchestrator's brief of 25 Nov for #230/#231; built provisionally, awaiting
acceptance). A failed step's retry basis is read back from its attempt's request, so a
reload, which folds the log again, keeps it; its plan reads the same basis as its run. Only
the inputs a run's value fills take it, a default stays a default, and once the step
succeeds, is skipped or is reset by an earlier step running again, it starts from the
start's values again. Real planner and fold, synthetic logs; fictional values only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import InputDeclaration
from dmw.content.process.value_kinds import ValueKind
from dmw.content.public.process import StepStart
from dmw.kernel.ids import ItemId, TurnId
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED, retried_values
from dmw.threads.preparation.wiring_facts import person_inputs, wiring_facts
from dmw.threads.protocol.turns import TurnOutcome
from tests.threads.log_builder import LogBuilder
from tests.threads.planned_workflows import agent_step, planned, text_input

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.preparation.retry_basis import RetriedValues
    from dmw.threads.services.turns.outlines import PlannedOutline

ON_REQUEST: Final = StepStart.ON_REQUEST
# `feedback` is read by the step's placeholder, so a run's value fills it; `notes` is read by
# none, so no run's value fills it.
NOTES: Final = text_input("notes")
FEEDBACK: Final = text_input("feedback")
ONE_STEP: Final = planned(("draft", agent_step(FEEDBACK, NOTES), ON_REQUEST, {}))
# `outline` runs first; `draft` comes after it and is reset when `outline` runs again.
TWO_STEPS: Final = planned(
    ("outline", agent_step(), ON_REQUEST, {}),
    ("draft", agent_step(FEEDBACK), ON_REQUEST, {}),
)
START: Final = "Fictional feedback from the start."
RAN_WITH: Final = "Fictional feedback the attempt ran with."


def _ran(
    log: LogBuilder, step_key: str, outcome: TurnOutcome, values: dict[str, JsonValue]
) -> None:
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key=step_key, input_values=values), outcome=outcome)


def _started(values: dict[str, JsonValue] | None = None) -> LogBuilder:
    return LogBuilder().started(workflow=True, input_values=values).attached()


def _retried(log: LogBuilder, workflow: PlannedOutline = ONE_STEP) -> RetriedValues:
    """The basis as a load reads it: folded from the log, then read back with the planner."""
    view = fold_path(log.entries, workflow.outline, first_own_number=log.first)
    return retried_values(workflow.planner, view, log.entries)


def test_a_failed_steps_plan_takes_the_value_its_attempt_ran_with_over_the_starts() -> None:
    log = _started({"draft.feedback": START})
    _ran(log, "draft", TurnOutcome.FAILED, {"feedback": RAN_WITH})

    retried = _retried(log)
    assert retried == {"draft": {"feedback": RAN_WITH}}
    view = fold_path(log.entries, ONE_STEP.outline, first_own_number=log.first)
    assert wiring_facts(view, retried).values["draft.feedback"] == RAN_WITH


def test_a_value_given_only_to_the_failed_attempt_is_not_asked_of_a_person_again() -> None:
    """A step with no start value, run with a typed value: after it fails, a reload neither
    loses the value nor asks for it again."""
    log = _started()
    view = fold_path(log.entries, ONE_STEP.outline, first_own_number=log.first)
    assert person_inputs(ONE_STEP.planner, view, NOTHING_RETRIED)["draft"] == {"feedback"}
    _ran(log, "draft", TurnOutcome.FAILED, {"feedback": RAN_WITH})

    view = fold_path(log.entries, ONE_STEP.outline, first_own_number=log.first)
    assert person_inputs(ONE_STEP.planner, view, _retried(log))["draft"] == frozenset()


def test_only_inputs_a_runs_value_fills_take_the_attempts_values() -> None:
    log = _started()
    _ran(log, "draft", TurnOutcome.FAILED, {"feedback": RAN_WITH, "notes": "Not a run value."})

    assert _retried(log) == {"draft": {"feedback": RAN_WITH}}


def test_a_default_stays_a_default_unless_the_run_gave_it_over_the_starts_value() -> None:
    """Review round 1, S1: the log keeps the value, not where it came from, so a value equal
    to the default is the run's own when the start gave another."""
    defaulted = InputDeclaration(
        name="feedback",
        accepts=(TypeRef.of_stored(ValueKind.TEXT),),
        required=True,
        label="Feedback",
        description="",
        default="Fictional default feedback.",
    )
    workflow = planned(("draft", agent_step(defaulted), ON_REQUEST, {}))
    log = _started()
    _ran(log, "draft", TurnOutcome.FAILED, {"feedback": "Fictional default feedback."})
    assert _retried(log, workflow) == NOTHING_RETRIED

    given_over_start = _started({"draft.feedback": START})
    _ran(given_over_start, "draft", TurnOutcome.FAILED, {"feedback": "Fictional default feedback."})
    assert _retried(given_over_start, workflow) == {
        "draft": {"feedback": "Fictional default feedback."}
    }


def test_a_step_version_run_ad_hoc_under_the_key_gives_the_step_no_basis() -> None:
    """Review round 1, S5: only an attempt of the Workflow's own step version counts."""
    log = _started()
    _ran(log, "draft", TurnOutcome.FAILED, {"feedback": RAN_WITH})
    turn = TurnId.generate()
    ad_hoc = log.requested(
        turn,
        step_key="draft",
        input_values={"feedback": "Fictional feedback of another step version."},
        step=f"{ItemId.generate()}@{'e' * 40}",
    )
    log.finished(turn, ad_hoc, outcome=TurnOutcome.FAILED)
    view = fold_path(log.entries, ONE_STEP.outline, first_own_number=log.first)
    assert view.step_requests["draft"] == ad_hoc
    assert view.step_progress["draft"].state is StepProgressState.FAILED

    assert _retried(log) == NOTHING_RETRIED


def test_a_step_never_run_or_run_successfully_starts_from_the_starts_values() -> None:
    never = _started({"draft.feedback": START})
    assert _retried(never) == NOTHING_RETRIED

    succeeded = _started({"draft.feedback": START})
    _ran(succeeded, "draft", TurnOutcome.FAILED, {"feedback": RAN_WITH})
    _ran(succeeded, "draft", TurnOutcome.COMPLETED, {"feedback": RAN_WITH})
    assert _retried(succeeded) == NOTHING_RETRIED


def test_a_failed_step_skipped_or_reset_starts_from_the_starts_values() -> None:
    skipped = _started()
    _ran(skipped, "draft", TurnOutcome.FAILED, {"feedback": RAN_WITH})
    skipped.skipped("draft")
    assert _retried(skipped) == NOTHING_RETRIED

    reset = _started()
    _ran(reset, "outline", TurnOutcome.COMPLETED, {})
    _ran(reset, "draft", TurnOutcome.FAILED, {"feedback": RAN_WITH})
    assert _retried(reset, TWO_STEPS) == {"draft": {"feedback": RAN_WITH}}
    turn = TurnId.generate()
    reset.requested(turn, step_key="outline")
    assert _retried(reset, TWO_STEPS) == NOTHING_RETRIED
