"""Every Workflow DMW seeds runs end to end. Johannes keeps process changes with the process
assistant, "Ok but only if the processes that are up now already proofed to work" (2 Nov 2026,
09:35, docs/sources/johannes-intent-2026-10-26.md). One test per Workflow in
seed/processes/items/workflows: it starts the Workflow on the seeded entry, runs every step to
the Run's completion with the fake connector over the real API, answers as the person where a
step asks one, and checks that each step's output is what its definition says it makes. Runs A
to C (test_acceptance_script.py) prove the rest of the modelling and guideline Workflows and
the process assistant's proposal; these tests add what those leave out. Fictional seed, people
and texts only."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.checks import CheckKind, CheckStatus
from tests.api.library_extraction import connected_connector, prepare
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    attach,
    call,
    completed,
    finish_agent,
    go_live,
    last_result,
    proposed_change_set,
    proposed_from,
    requested,
    run_step,
    seed_demo,
    start_run,
    step_outputs,
)
from tests.e2e.acceptance_script import (
    ASK,
    GUIDELINE_TEXT,
    GUIDELINE_WORKFLOW,
    MODELLING_WORKFLOW,
    OFFICES,
    ONTOLOGY,
    REVIEW_COMMENT,
    annotate,
    check_report,
    confirm_annotations,
    propose_model_change,
    propose_offices,
    render_guideline,
)
from tests.seed.seed_files import GUIDELINE_ITEM_ID, PETITIONS, SEED_DIRECTORY
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration

PREPARE_WORKFLOW: Final = "01a153ae-35c1-736a-b530-cd9ab777fe90"
QUESTIONS_WORKFLOW: Final = "01a153ae-35c1-736a-b530-cd9d56750200"
EXTRACTION_WORKFLOW: Final = "01a153bc-62c0-7702-84d4-97cc0e417c72"
IMPROVE_WORKFLOW: Final = "01a153ae-35c1-736a-b530-cd9c58d6af05"
PROVEN: Final = {
    PREPARE_WORKFLOW,
    GUIDELINE_WORKFLOW,
    MODELLING_WORKFLOW,
    QUESTIONS_WORKFLOW,
    EXTRACTION_WORKFLOW,
    IMPROVE_WORKFLOW,
}
"""The seeded Workflows the tests below run, one each."""
ABBREVIATIONS: Final = "01a153ae-35c1-736a-b530-cd848cb298b5"
LABELS: Final = "01a153ae-35c1-736a-b530-cd9e258c6670"
MARKED: Final = ["Ortwin Fabelmann", "par. eccl. s. Petri"]
"""What the fake agent marks in the entry (`annotate`)."""
REQUEST: Final = "We need to know which persons the register names."
QUESTION: Final = "Which persons does the register name?"
ASSISTANT_ANSWER: Final = "Nothing to change in the process for this entry."


def test_every_seeded_workflow_runs_here() -> None:
    """A Workflow seeded without a test of its own here fails this test."""
    seeded = {
        json.loads(path.read_text(encoding="utf-8"))["item_id"]
        for path in (SEED_DIRECTORY / "items" / "workflows").glob("*.json")
    }
    assert seeded == PROVEN


def test_prepare_the_entry_writes_out_its_text_for_the_steps_that_read_it(
    api_world: ApiWorld,
) -> None:
    demo = seed_demo(api_world)
    workflow = demo.reference(PREPARE_WORKFLOW)
    with connected_connector(api_world) as connector:
        thread = start_run(demo, workflow, "Prepare Ortwin's entry")
        start = attach(demo, thread, connector)
        assert at(start, "step_key") == "expand"
        units = at(start, "tool", "inputs", "units", "value")
        prepare(connector, start)
        done = completed(demo, thread)

    read = _read(requested(demo, thread, "tool_turn_requested", "expand"))
    assert read == {"table": [demo.reference(ABBREVIATIONS)], "units": [demo.entry]}
    expanded = step_outputs(demo, thread, "expand")["expanded"]
    assert (at(expanded, "value_kind"), at(expanded, "value")) == ("text_units", units)
    assert at(done, "workflow") == workflow


def test_building_the_guideline_proposes_the_rendered_guideline(api_world: ApiWorld) -> None:
    demo = seed_demo(api_world)
    workflow = demo.reference(GUIDELINE_WORKFLOW)
    with connected_connector(api_world) as connector:
        thread = start_run(demo, workflow, "Build the guideline")
        render_guideline(connector, attach(demo, thread, connector))
        done = completed(demo, thread)

    read = _read(requested(demo, thread, "tool_turn_requested", "render"))
    assert read["label_list"] == [demo.reference(LABELS)]
    assert demo.reference(ONTOLOGY) in read["terms"], "the term cards come from the ontology"
    outputs = step_outputs(demo, thread, "render")
    assert at(outputs["guideline"], "value_kind") == "item"
    view = demo.get(f"/content/change-sets/{at(outputs['result'], 'change_set_id')}")
    title = "Annotation guideline from the current label list and ontology"
    assert (at(view, "change_set", "title"), at(view, "change_set", "state")) == (title, "open")
    (item,) = each(view, "items")
    assert (at(item, "item_id"), at(item, "change")) == (GUIDELINE_ITEM_ID, "modified")
    assert GUIDELINE_TEXT in str(at(_item(demo, item), "definition", "content"))
    assert at(done, "workflow") == workflow


def test_modelling_mode_runs_from_the_entry_to_the_assistant(api_world: ApiWorld) -> None:
    demo = seed_demo(api_world)
    workflow = demo.reference(MODELLING_WORKFLOW)
    with connected_connector(api_world) as connector:
        thread = start_run(demo, workflow, "Model Ortwin's entry")
        annotate(demo, connector, attach(demo, thread, connector))
        review = confirm_annotations(demo, thread)
        propose_model_change(demo, connector, demo.next_start(connector))
        report = check_report(demo, thread)
        _answer_without_change(demo, connector, thread)
        done = completed(demo, thread)

    (proposal,) = proposed_from(demo, thread, review)
    (artifact,) = each(proposal, "items")
    assert (at(artifact, "kind"), at(artifact, "change")) == ("artifact", "added")
    annotations = at(_item(demo, artifact), "definition", "content", "annotations")
    assert [at(mark, "quote") for mark in each(annotations)] == MARKED, "the reviewed set"
    propose = str(at(requested(demo, thread, "turn_requested", "propose"), "input"))
    assert REVIEW_COMMENT in propose, "the review's comment reaches the modelling step"
    assert all(quote in propose for quote in MARKED), "and so do the reviewed annotations"
    assert at(report, "change_set_id") == proposed_change_set(demo, thread)
    assert at(done, "workflow") == workflow


def test_drafting_questions_runs_from_the_request_to_their_checks(api_world: ApiWorld) -> None:
    demo = seed_demo(api_world)
    workflow = demo.reference(QUESTIONS_WORKFLOW)
    with connected_connector(api_world) as connector:
        thread = start_run(demo, workflow, "Ask which persons the register names")
        go_live(demo, thread)
        answer(demo, thread, "describe", comment=REQUEST)
        _draft_question(demo, connector, demo.next_start(connector))
        answer(demo, thread, "decide", choice="keep")
        report = check_report(demo, thread)
        done = completed(demo, thread)

    assert REQUEST in str(at(requested(demo, thread, "turn_requested", "draft"), "input"))
    change_set = str(at(step_outputs(demo, thread, "draft")["result"], "change_set_id"))
    (item,) = each(demo.get(f"/content/change-sets/{change_set}"), "items")
    assert (at(item, "kind"), at(item, "change")) == ("competency_question", "added")
    assert at(_item(demo, item), "competency_question", "question") == QUESTION
    decide = requested(demo, thread, "human_step_requested", "decide")
    shown = [at(shown, "value", "change_set_id") for shown in each(decide, "inputs")]
    assert shown == [change_set], "the person decides on the drafted change set"
    assert at(report, "change_set_id") == change_set
    (checked,) = (
        result
        for result in each(report, "results")
        if at(result, "kind") == CheckKind.COMPETENCY_QUESTION and at(result, "title") == QUESTION
    )
    assert at(checked, "status") == CheckStatus.PASSED, checked
    assert at(done, "workflow") == workflow


def test_extraction_mode_records_the_reviewed_extraction_as_knowledge_data(
    api_world: ApiWorld,
) -> None:
    demo = seed_demo(api_world)
    workflow = demo.reference(EXTRACTION_WORKFLOW)
    with connected_connector(api_world) as connector:
        thread = start_run(demo, workflow, "Extract Ortwin's entry")
        annotate(demo, connector, attach(demo, thread, connector), step_key="extract")
        extracted = last_result(demo, thread)
        review = answer(demo, thread, "review_extraction", result=extracted, comment="Exact.")
        _answer_without_change(demo, connector, thread)
        done = completed(demo, thread)

    listed = demo.get(f"/projects/{demo.project_id}/knowledge-data/extractions")
    source = f"{thread}#{review}"
    (recorded,) = (item for item in each(listed, "items") if at(item, "source") == source)
    facts = ("state", "kind", "generation", "statements")
    assert [at(recorded, fact) for fact in facts] == ["proposed", "annotations", "human_review", 2]
    assert at(done, "workflow") == workflow


def test_improve_this_process_proposes_the_described_change(api_world: ApiWorld) -> None:
    demo = seed_demo(api_world)
    workflow = demo.reference(IMPROVE_WORKFLOW)
    with connected_connector(api_world) as connector:
        thread = start_run(demo, workflow, "Mark offices too")
        go_live(demo, thread)
        answer(demo, thread, "describe", comment=ASK)
        propose_offices(demo, connector, demo.next_start(connector))
        done = completed(demo, thread)

    assert ASK in str(at(requested(demo, thread, "turn_requested", "assistant"), "input"))
    change_set = str(at(step_outputs(demo, thread, "assistant")["result"], "change_set_id"))
    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "open", "it waits for the curators"
    (prompt,) = (item for item in each(view, "items") if at(item, "kind") == "prompt")
    assert OFFICES in str(at(_item(demo, prompt), "definition", "text"))
    assert at(done, "workflow") == workflow


def _draft_question(
    demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]
) -> None:
    """The drafting agent proposes one competency question the seeded examples answer."""
    assert at(start, "step_key") == "draft"
    accept_turn(connector, start)
    question: JsonValue = {
        "kind": "competency_question",
        "question": QUESTION,
        "sparql": f"PREFIX pet: <{PETITIONS}>\nSELECT ?person WHERE {{ ?person a pet:Person . }}\n",
        "example_answer": "Ortwin Fabelmann",
        "expected_result": {"kind": "at_least_one_solution"},
        "inference": "owl_2_rl",
        "tags": ["persons"],
    }
    edits: list[JsonValue] = [{"operation": "create", "content": question}]
    proposed = call(demo, start, "propose_change_set", {"title": QUESTION, "edits": edits})
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Drafted one question.")


def _answer_without_change(demo: Demo, connector: WebSocketTestSession, thread: str) -> None:
    """The host asks the Workflow's on-request process assistant, which answers and proposes
    nothing: its change set output is optional."""
    run_step(demo, thread, "assistant")
    start = demo.next_start(connector)
    assert at(start, "step_key") == "assistant"
    accept_turn(connector, start)
    finish_agent(connector, start, ASSISTANT_ANSWER)


def _read(request: dict[str, JsonValue]) -> dict[str, list[object]]:
    """What a tool turn's inputs read, by input (invariant 2, NFR-16)."""
    return {
        str(at(use, "input")): each(use, "references_read")
        for use in each(request, "versions_used", "inputs")
    }


def _item(demo: Demo, change: object) -> dict[str, JsonValue]:
    """The item version a change set's change made."""
    return demo.get(f"/content/items/{at(change, 'new')}")
