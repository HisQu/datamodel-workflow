"""Spec: F33 and point 8 (Johannes, 27 Oct; W-7 as amended, option B, accepted), as one
answer (WD-1+3 D-3): what a person still gives a step first is module B's plan with what has
run (`wiring_facts.person_inputs`), and the runner, the Thread's status and a batch's view of
its item all read it. The
start's values, the values a run to a step sent, an output on the path, the fork point's
included, and an output a switch carried in each fill an input. A wired input whose step
settled without it, with no default, is the person's to give, as an unwired one is (D-5,
option a). Real planner and fold; fictional content only."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_files import parse_definition
from dmw.content.public.process import FORK_POINT_STEP, OutputPartName, StepContent, StepStart
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from dmw.threads.batches.domain.observation import ChildStatus, observe_child
from dmw.threads.domain.entries import CorrectionBase, ThreadEntry
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.runner import NoDecision, RequestAgentTurn, RequestHumanStep, decide
from dmw.threads.domain.thread_status import folded_steps
from dmw.threads.domain.workflow_event_entries import (
    RunValues,
    WorkflowEventKind,
    WorkflowEventPayload,
)
from dmw.threads.preparation.retry_basis import NOTHING_RETRIED
from dmw.threads.preparation.wiring_facts import person_inputs
from tests.threads.log_builder import LogBuilder
from tests.threads.planned_workflows import agent_step, planned, text_input
from tests.threads.services.turns.test_fork_point_binding import _instance_data, _reviewed

if TYPE_CHECKING:
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.services.turns.outlines import PlannedOutline

LIBRARY_STEPS: Final = Path(__file__).resolve().parents[3] / "seed" / "library" / "items" / "steps"
AUTO: Final = StepStart.AUTOMATIC
FEEDBACK: Final = text_input("feedback")
# One step that takes feedback nothing wires: the person gives it.
ASKING: Final = planned(("annotate", agent_step(FEEDBACK), AUTO, {}))


def _view(log: LogBuilder, workflow: PlannedOutline) -> PathView:
    return fold_path(log.entries, workflow.outline, first_own_number=log.first)


def _decide(view: PathView, workflow: PlannedOutline) -> object:
    asked = person_inputs(workflow.planner, view, NOTHING_RETRIED)
    return decide(view, workflow.outline, asked, serves_participants=False)


def test_an_input_nothing_fills_is_the_persons_until_the_start_gives_it() -> None:
    log = LogBuilder().started(workflow=True).attached()
    view = _view(log, ASKING)

    assert person_inputs(ASKING.planner, view, NOTHING_RETRIED) == {
        "annotate": frozenset({"feedback"})
    }
    assert isinstance(_decide(view, ASKING), NoDecision)
    (step,) = folded_steps(
        view, ASKING.outline, person_inputs(ASKING.planner, view, NOTHING_RETRIED)
    )
    assert step.lacks_input

    given = LogBuilder().started(workflow=True, input_values={"annotate.feedback": "Fictional"})
    given_view = _view(given.attached(), ASKING)
    assert person_inputs(ASKING.planner, given_view, NOTHING_RETRIED) == {"annotate": frozenset()}
    decision = _decide(given_view, ASKING)
    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "annotate"


def test_a_value_sent_with_a_run_to_a_step_fills_the_input_it_asked_for() -> None:
    """Sol S1 of F100: the step waits for a person's input; the run brought it."""
    workflow = planned(
        ("first", agent_step(FEEDBACK), AUTO, {}), ("target", agent_step(), AUTO, {})
    )
    log = LogBuilder().started(workflow=True).attached()
    assert isinstance(_decide(_view(log, workflow), workflow), NoDecision)

    log.appended(
        WorkflowEventPayload(
            kind="workflow_event",
            event=WorkflowEventKind.RUN_TO,
            step_key="target",
            workflow=None,
            run_values=RunValues(step_key="first", values={"feedback": "Fictional feedback"}),
        )
    )
    decision = _decide(_view(log, workflow), workflow)
    assert isinstance(decision, RequestAgentTurn)
    assert decision.step_key == "first"


def test_a_wired_input_waits_for_its_step_and_is_the_persons_once_it_was_skipped() -> None:
    """D-5 (a): a skipped step gave nothing, and no default fills its wire. A batch that
    skipped that step, as it skips steps that wait for a person, sees the next one waiting
    for one too (Sol S1b-1 S1), so its item neither runs on nor holds its slot."""
    workflow = planned(
        ("outline", agent_step(), StepStart.ON_REQUEST, {}),
        ("draft", agent_step(text_input("feedback")), AUTO, {"feedback": ("outline", "result")}),
    )
    log = LogBuilder().started(workflow=True).attached()
    assert (
        person_inputs(workflow.planner, _view(log, workflow), NOTHING_RETRIED)["draft"]
        == frozenset()
    )

    log.skipped("outline")
    view = _view(log, workflow)
    asked = person_inputs(workflow.planner, view, NOTHING_RETRIED)
    assert asked["draft"] == frozenset({"feedback"})
    assert isinstance(_decide(view, workflow), NoDecision)
    observed = observe_child(view, workflow.outline, asked, log.entries)
    assert (observed.status, observed.waiting_step) == (ChildStatus.WAITING_FOR_HUMAN, "draft")


def test_a_correction_forks_result_fills_the_review_so_running_to_it_requests_it() -> None:
    """F-1 (WD-1+3): `correct-knowledge-data`'s review takes the fork point's result. A fresh
    start asks a person for it; a correction fork holds it, so the review needs no input and
    "run to here" requests it."""
    review = parse_definition((LIBRARY_STEPS / "review-the-instance-data.json").read_bytes())
    assert isinstance(review.content, StepContent)
    correction = VersionRef(item_id=ItemId.generate(), version=GitObjectId("e" * 40))
    wire = (FORK_POINT_STEP, OutputPartName.RESULT.value)
    workflow = planned(
        ("correct", review.content.definition, AUTO, {"instance_data": wire}),
        workflow=correction,
    )
    # Nothing ran: no fork holds a result.
    fresh = LogBuilder().started(workflow=False)
    assert person_inputs(workflow.planner, _view(fresh, workflow), NOTHING_RETRIED) == {
        "correct": frozenset({"instance_data"})
    }

    parent = LogBuilder().started(workflow=False)
    first = _reviewed(parent, "Ada")
    fork = LogBuilder(first=first + 1).forked(f"{parent.thread_id}#{first}", workflow=correction)
    stored = fork.entries[0].model_dump(mode="json")
    stored["payload"]["correction_base"] = CorrectionBase(
        result_ref=f"{parent.thread_id}#{first}/r1", output=_instance_data("Adelheid")
    ).model_dump(mode="json")
    fork.entries[0] = ThreadEntry.model_validate(stored)
    fork.attached()
    fork.appended(
        WorkflowEventPayload(
            kind="workflow_event", event=WorkflowEventKind.RUN_TO, step_key="correct", workflow=None
        )
    )
    view = fold_path(
        [*parent.entries, *fork.entries], workflow.outline, first_own_number=fork.first
    )

    asked = person_inputs(workflow.planner, view, NOTHING_RETRIED)
    assert asked == {"correct": frozenset()}
    assert not folded_steps(view, workflow.outline, asked)[0].lacks_input
    decision = decide(view, workflow.outline, asked, serves_participants=False)
    assert isinstance(decision, RequestHumanStep)
    assert decision.step_key == "correct"
