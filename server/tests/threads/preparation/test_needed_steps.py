"""Spec: Johannes, 13 Nov 20:12, "this is probably best designed only with optional steps /
How can we guarantee inputs that previous steps deliver otherwise", as the draft record "A
step can be skipped only when no later step needs what it delivers" decides it (D1, built
provisionally, awaiting acceptance): a step may be skipped only when no later step requires
what it delivers, and module B's plan decides that (`needed_steps`). A required input only
its output fills needs it; an optional input, one a default covers, or one whose output is
already there needs nothing. Module C refuses the skip by it. Real planner; fictional
content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import (
    NOTHING_NEEDED,
    StepContent,
    StepStart,
    WiringFacts,
    needed_steps,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.preparation.wiring_facts import needed_by_later_steps, person_inputs
from dmw.threads.protocol.turns import TurnOutcome
from dmw.threads.services.thread_log.guards import require_deferrable, require_skippable
from tests.threads.log_builder import LogBuilder
from tests.threads.planned_workflows import agent_step, planned, text_input

if TYPE_CHECKING:
    from dmw.content.process.declarations.model import InputDeclaration
    from dmw.threads.services.turns.outlines import PlannedOutline

AUTO: Final = StepStart.AUTOMATIC
FEEDBACK: Final = text_input("feedback")
REVIEW: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Review the marks",
            "description": "A participant confirms or corrects the fictional marks.",
            "instructions": "Confirm the marks, or correct them.",
            "inputs": {"annotations": {"accepts": ["annotations"], "required": True}},
            "response": {"kind": "review_output", "input": "annotations", "comment": "optional"},
        },
    }
).definition
ACCEPT: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Accept the marks",
            "description": "A curator accepts the fictional marks, or rejects them.",
            "instructions": "Accept the marks, or reject them with a reason.",
            "inputs": {"result": {"accepts": ["annotations"], "required": True}},
            "response": {"kind": "decide_results", "input": "result"},
        },
    }
).definition


def _fed_by_outline(feedback: InputDeclaration) -> PlannedOutline:
    """`outline`, started on request, then `draft`, whose `feedback` reads its result."""
    return planned(
        ("outline", agent_step(), StepStart.ON_REQUEST, {}),
        ("draft", agent_step(feedback), AUTO, {"feedback": ("outline", "result")}),
    )


def _needs(workflow: PlannedOutline, facts: WiringFacts | None = None) -> object:
    planner = workflow.planner
    return needed_steps(planner.flat, planner.plans, facts or WiringFacts())


def test_a_step_whose_output_a_later_required_input_reads_is_needed() -> None:
    assert _needs(_fed_by_outline(FEEDBACK)) == {"outline": frozenset({"draft.feedback"})}


@pytest.mark.parametrize(
    "feedback",
    [
        FEEDBACK.model_copy(update={"required": False}),
        FEEDBACK.model_copy(update={"default": "Fictional feedback"}),
    ],
    ids=["optional", "defaulted"],
)
def test_a_step_that_feeds_only_an_optional_or_defaulted_input_is_needed_by_none(
    feedback: InputDeclaration,
) -> None:
    assert _needs(_fed_by_outline(feedback)) == {}


def test_a_step_whose_output_is_there_already_is_needed_by_none() -> None:
    produced = WiringFacts(produced=frozenset({("outline", "result")}))
    assert _needs(_fed_by_outline(FEEDBACK), produced) == {}


def test_a_run_value_that_fills_the_input_leaves_the_step_needed_by_none() -> None:
    given = WiringFacts(values={"draft.feedback": "Fictional feedback"})
    assert _needs(_fed_by_outline(FEEDBACK), given) == {}


def test_a_review_whose_result_an_acceptance_step_decides_is_needed_by_none() -> None:
    """ADR-0047, D3: acceptance takes up each review of its result's chain that was passed
    over, so neither the review it decides nor an earlier review in that chain is needed, and
    a batch's "review at the end" defers them. The step the chain reviews stays needed."""
    reviewed: dict[str, tuple[str, str]] = {"annotations": ("annotate", "result")}
    workflow = planned(
        ("annotate", agent_step(), AUTO, {}),
        ("review", REVIEW, AUTO, reviewed),
        ("check", REVIEW, AUTO, {"annotations": ("review", "result")}),
        ("accept", ACCEPT, AUTO, {"result": ("check", "result")}),
    )
    assert _needs(workflow) == {"annotate": frozenset({"review.annotations"})}


def test_skipping_or_deferring_a_step_a_later_step_needs_is_refused() -> None:
    """A person's skip and a batch's deferral are refused with what needs the step; with
    nothing needing it, both pass."""
    workflow = _fed_by_outline(FEEDBACK)
    log = LogBuilder().started(workflow=True).attached()
    view = fold_path(log.entries, workflow.outline, first_own_number=log.first)
    needed = needed_by_later_steps(workflow.planner, view)

    with pytest.raises(DmwError) as refused:
        require_skippable(view, "outline", needed)
    assert refused.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert refused.value.details["needed_by"] == "draft.feedback"
    with pytest.raises(DmwError) as deferral_refused:
        require_deferrable(view, workflow.outline, "outline", needed)
    assert deferral_refused.value.details["needed_by"] == "draft.feedback"
    require_skippable(view, "outline", NOTHING_NEEDED)
    require_deferrable(view, workflow.outline, "outline", NOTHING_NEEDED)


def test_a_needed_step_that_failed_may_be_skipped_and_a_person_gives_the_later_input() -> None:
    """The orchestrator, 19 Nov 15:49: until "Give its result yourself" (D2) is built, Skip is
    the only way past a step that cannot succeed (a rerun fails again, an ad hoc run moves
    no step). So a failed step a later step needs may still be skipped; the later step then
    becomes due and asks a person for what it lacks, so it never runs on nothing (Johannes,
    13 Nov 20:12)."""
    workflow = _fed_by_outline(FEEDBACK)
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    log.finished(turn, log.requested(turn, step_key="outline"), outcome=TurnOutcome.FAILED)
    failed = fold_path(log.entries, workflow.outline, first_own_number=log.first)
    assert failed.step_progress["outline"].state is StepProgressState.FAILED

    require_skippable(failed, "outline", needed_by_later_steps(workflow.planner, failed))

    log.skipped("outline")
    skipped = fold_path(log.entries, workflow.outline, first_own_number=log.first)
    assert skipped.step_progress["draft"].state is StepProgressState.DUE
    assert person_inputs(workflow.planner, skipped)["draft"] == frozenset({"feedback"})


def test_a_run_that_skipped_a_needed_step_keeps_its_history() -> None:
    """Earlier Runs keep their history (D4): a skip already recorded reads as before, and the
    later step still asks a person for what it lacks."""
    workflow = _fed_by_outline(FEEDBACK)
    log = LogBuilder().started(workflow=True).attached()
    log.skipped("outline")
    view = fold_path(log.entries, workflow.outline, first_own_number=log.first)

    assert view.step_progress["outline"].state is StepProgressState.SKIPPED
    assert person_inputs(workflow.planner, view)["draft"] == frozenset({"feedback"})
