"""Spec: #100 cut 1b (the orchestrator, 19 Nov 18:19 and 18:23; ADR-0047 D3, D4; built
provisionally, awaiting acceptance). A review that is passed over hands on what it reviewed as
its `result`, unreviewed: a later step that reads the review's result has its input, and
acceptance still takes the review up, so no step needs the review. An agent or tool step only
such a hand-on fills does not start by itself: it waits as a step on request does, until a
person runs it or a run to a step reaches it; a person step is still asked. An earlier Run
reads the same at the start's wake, with nothing stored rewritten. Pure; fictional content."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.public.process import (
    InputDeclaration,
    StepContent,
    StepStart,
    ValueKind,
    WiringFacts,
    needed_steps,
)
from dmw.kernel.errors import ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads.batches.domain.observation import ChildStatus, observe_child
from dmw.threads.batches.domain.settings import HumanStepHandling, defers_waiting_step
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import NOTHING, RequestAgentTurn, RequestHumanStep, decide
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED
from dmw.threads.preparation.turn_inputs import wired_or_carried
from dmw.threads.preparation.wiring_facts import needed_by_later_steps, planned_waits
from dmw.threads.protocol.turns import AgentSessionMode, ProviderContact, TurnOutcome
from tests.content.fictional_definitions import REVIEW_STEP
from tests.threads.log_builder import LogBuilder
from tests.threads.planned_workflows import agent_step, planned
from tests.threads.services.mcp_calls.test_reviewed_annotation_proposals import AGENT

if TYPE_CHECKING:
    from dmw.content.process.steps import StepDefinition
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.services.turns.outlines import PlannedOutline

AUTO: Final = StepStart.AUTOMATIC
MARKS: Final = InputDeclaration(
    name="annotations",
    accepts=(TypeRef.of_stored(ValueKind.ANNOTATIONS),),
    required=True,
    label="Annotations",
    description="",
)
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
SAVE: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "tool",
            "name": "Save the marks",
            "description": "",
            "tool": "builtin:save_annotations@1",
            "inputs": {},
            "input_slots": {"annotations": {"accepts": ["annotations"], "required": True}},
            "parameters": {},
            "propose": None,
            "requirements": [],
            "limits": None,
        },
    }
).definition


def _reviewed_then(key: str, step: StepDefinition, slot: str) -> PlannedOutline:
    """`annotate`, its `review`, then `key`, whose `slot` reads the review's result."""
    return planned(
        ("annotate", agent_step(), AUTO, {}),
        ("review", REVIEW_STEP.definition, AUTO, {"annotations": ("annotate", "result")}),
        (key, step, AUTO, {slot: ("review", "result")}),
    )


ACCEPTING: Final = _reviewed_then("accept", ACCEPT, "result")
REFINING: Final = _reviewed_then("refine", agent_step(MARKS), "annotations")
SAVING: Final = _reviewed_then("save", SAVE, "annotations")


def _passed_over(workflow: PlannedOutline) -> tuple[PathView, int]:
    """The agent marks the entry and its review is passed over, as a batch's "review at the
    end" or a person's skip writes it, and as an earlier Run holds it: the view, and the
    agent's output entry."""
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate", required=True)
    output = log.step_output(turn, AGENT)
    log.finished(turn, request, output_entry=output)
    log.skipped("review")
    return fold_path(log.entries, workflow.outline, first_own_number=log.first), output


def _wake(workflow: PlannedOutline, view: PathView) -> object:
    """What the runner decides for the Run at a wake, the server's start's included."""
    asks, handed_on = planned_waits(workflow.planner, view, NOTHING_RETRIED)
    return decide(
        view,
        workflow.outline,
        asks,
        serves_participants=False,
        needed_steps=needed_by_later_steps(workflow.planner, view, NOTHING_RETRIED),
        handed_on=handed_on,
    )


def test_a_review_whose_result_a_later_step_reads_is_needed_by_none() -> None:
    """The step it reviewed is needed, by the review and by the step after it."""
    planner = ACCEPTING.planner
    assert needed_steps(planner.flat, planner.plans, WiringFacts()) == {
        "annotate": frozenset({"review.annotations", "accept.result"})
    }


def test_a_chain_of_passed_over_reviews_hands_on_what_the_first_one_reviewed() -> None:
    workflow = planned(
        ("annotate", agent_step(), AUTO, {}),
        ("review", REVIEW_STEP.definition, AUTO, {"annotations": ("annotate", "result")}),
        ("check", REVIEW_STEP.definition, AUTO, {"annotations": ("review", "result")}),
        ("accept", ACCEPT, AUTO, {"result": ("check", "result")}),
    )
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate", required=True)
    log.finished(turn, request, output_entry=log.step_output(turn, AGENT))
    log.skipped("review")
    log.skipped("check")
    view = fold_path(log.entries, workflow.outline, first_own_number=log.first)

    assert view.handed_on[("check", "result")] == ("annotate", "result")
    assert isinstance(_wake(workflow, view), RequestHumanStep)


def test_the_acceptance_after_a_passed_over_review_is_asked_with_what_the_agent_gave() -> None:
    """Its input is the agent's output, handed on; the curator is asked at the wake."""
    view, output = _passed_over(ACCEPTING)

    found = wired_or_carried(view, ACCEPTING.outline.step("accept"), "result")
    assert found is not None
    assert found[0].entry == output
    decision = _wake(ACCEPTING, view)
    assert isinstance(decision, RequestHumanStep)
    assert decision.step_key == "accept"


def test_an_agent_or_tool_step_only_a_hand_on_fills_waits_to_be_run() -> None:
    """At the wake neither the agent step nor the built-in tool step starts, though a
    connector is attached; a run to the step starts it, as it starts a step on request."""
    for workflow, key in ((REFINING, "refine"), (SAVING, "save")):
        view, _ = _passed_over(workflow)
        assert planned_waits(workflow.planner, view, NOTHING_RETRIED)[1] == frozenset({key})

        assert _wake(workflow, view) is NOTHING
        ran_to = _wake(workflow, replace(view, run_to=key))
        assert ran_to is not NOTHING
        assert getattr(ran_to, "step_key", None) == key
    assert isinstance(
        _wake(REFINING, replace(_passed_over(REFINING)[0], run_to="refine")), RequestAgentTurn
    )


def test_such_a_step_whose_session_was_gone_is_not_retried_by_itself() -> None:
    """A person ran it and its connector no longer had the agent session (T-5): the fresh
    retry that would start by itself waits for the person too (Sol, cut 1b)."""
    log = LogBuilder().started(workflow=True).attached()
    turn = TurnId.generate()
    request = log.requested(turn, step_key="annotate", required=True)
    log.finished(turn, request, output_entry=log.step_output(turn, AGENT))
    log.skipped("review")
    refine = TurnId.generate()
    log.finished(
        refine,
        log.requested(refine, step_key="refine", session=AgentSessionMode.CONTINUE),
        outcome=TurnOutcome.FAILED,
        contact=ProviderContact.NONE,
        problem_code=ErrorCode.AGENT_SESSION_UNAVAILABLE.identifier,
    )
    view = fold_path(log.entries, REFINING.outline, first_own_number=log.first)
    assert view.step_progress["refine"].retry_fresh

    assert _wake(REFINING, view) is NOTHING


def test_a_batch_waits_at_such_a_step_for_a_person_and_never_defers_it() -> None:
    """In "review at the end", the batch reads its child as waiting for a person there."""
    view, _ = _passed_over(REFINING)
    asks, handed_on = planned_waits(REFINING.planner, view, NOTHING_RETRIED)

    observed = observe_child(view, REFINING.outline, asks, (), handed_on=handed_on)

    assert observed.status is ChildStatus.WAITING_FOR_HUMAN
    assert observed.waiting_step == "refine"
    assert not defers_waiting_step(
        HumanStepHandling.SKIP,
        None,
        vita_review_follows=False,
        reviews_a_result=False,
        decides_results=False,
        needed_later=False,
        handed_on=True,
    )
