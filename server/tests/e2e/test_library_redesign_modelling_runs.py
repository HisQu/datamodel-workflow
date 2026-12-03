"""The redesigned Annotation mode and Modelling mode run end to end in a project that pins the
library (docs/workflow-design-proposal.md 0.2 to 0.4; Johannes, 2 Nov 2026: "I take all
recommendations"). Each test starts one root on the project's entry with the fake connector over
the real API, answers as the person where a step asks one, and checks review loop L-A (0.7): the
agents read the raw entry and the intent, never written-out abbreviations; the modelling agent
adds its model and coverage record (D4) to the questions' change set; one merge saves all."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.checks import CheckStatus
from dmw.kernel.json_forms import compact_json_text
from tests.api.library_extraction import finish_tool
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    call,
    completed,
    finish_agent,
    go_live,
    input_text,
    item_made,
    merge_in_review,
    person_stops,
    renewed_step,
    requested,
    shown_inputs,
    step_outputs,
    waiting_step,
)
from tests.e2e.acceptance_script import mark
from tests.e2e.library_modelling_steps import (
    CANDIDATES,
    INTENT,
    MARKS,
    Consolidated,
    Drafted,
    after_examples,
    consolidate,
    draft_questions,
    propose_into,
)
from tests.e2e.library_project import (
    ABBREVIATION,
    EXAMPLE,
    current_connector,
    pinned_project,
)
from tests.support import at, each
from tests.threads.tool_run_support import input_value, request_of

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration

ANNOTATION: Final = "01a19cb5-642f-75be-9be3-20a90ebb1882"
"""Annotation mode: annotate the entry: its part, then save, review and merge."""
ANNOTATION_PART: Final = "01a1a0df-4f92-7311-89c3-39c8e93fc9df"
"""Annotate the entry, the part the two roots nest."""
ANNOTATION_SET: Final = "dmw-annotation-set/1"
MODELLING: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
"""Modelling mode: annotate and model, which runs it as its first part `annotation`."""
REVISED_MARKS: Final = MARKS[:1]
"""What it marks after the curator's talk asks for persons only."""


def test_annotate_the_entry_part_annotates_the_raw_entry_for_the_research_intent(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """Annotation mode's part (0.4 steps 1 to 4), which Annotation mode and Modelling mode
    nest: the person states the research intent; similar annotated examples are selected
    (the pool starts empty, 0.5); the agent, started on its own (5A), annotates the raw entry
    with the intent as its instruction; the annotations are checked. The part asks no person
    after the intent and saves nothing: the Workflow that nests it reviews and saves (D1
    corrected; D6 (b), Johannes 4 Nov 06:51: "only the very last gate for the datamodel merge
    waits for a curator")."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(ANNOTATION_PART, "Annotate Ortwin's entry")
        go_live(demo, thread)
        answer(demo, thread, "intent", comment=INTENT)
        annotate = after_examples(demo, connector, "examples.")
        mark(demo, connector, annotate, "annotate", MARKS)
        done = completed(demo, thread)

    assert person_stops(demo, thread) == {"intent"}, "no person step after the intent"
    _reads_the_raw_entry(input_text(requested(demo, thread, "turn_requested", "annotate")))
    checked = step_outputs(demo, thread, "check_annotations")["report"]
    assert at(checked, "value", "status") == "pass", "spans and labels checked before review"
    assert at(done, "workflow") == project.library_reference(ANNOTATION_PART)


def test_annotation_mode_new_saves_the_annotation_set_its_curator_reviews(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """0.4 step 5, D1 corrected and D6 (b) (Johannes, 4 Nov 06:51: "only the very last gate for
    the datamodel merge waits for a curator"): Annotation mode asks for the intent, then only for
    the curator's review. The part annotates and checks; save puts the set, an annotation-set
    artifact, in a change set; the curator sees the annotations and their check, talks with the
    agent once, which reaches annotate through save (E2), and merges the revised set."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(ANNOTATION, "Annotate and save Ortwin's entry")
        go_live(demo, thread)
        answer(demo, thread, "annotation.intent", comment=INTENT)
        annotate = after_examples(demo, connector, "annotation.examples.")
        mark(demo, connector, annotate, "annotation.annotate", MARKS)
        saved = step_outputs(demo, thread, "save")["change_set"]
        change_set = str(at(saved, "change_set_id"))
        shown = shown_inputs(demo, thread, "review")
        _talk_with_the_annotator(demo, connector, thread)
        merge_in_review(demo, thread, change_set, "The annotations stand as revised.")
        done = completed(demo, thread)

    assert person_stops(demo, thread) == {"annotation.intent", "review"}, "the curator's one review"
    assert shown == {"change_set", "annotations", "annotation_check"}
    resaved = step_outputs(demo, thread, "save")["change_set"]
    assert at(resaved, "change_set_id") == change_set, "the talk's rerun of save, same change set"
    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "merged", "the reviewed set is saved"
    (item,) = each(view, "items")
    definition = at(item_made(demo, item), "definition")
    assert at(definition, "schema") == ANNOTATION_SET
    marks = [
        (at(mark, "label"), at(mark, "quote"))
        for mark in each(definition, "content", "annotations")
    ]
    assert marks == [(label, quote) for _, quote, label in REVISED_MARKS], "the set as revised"
    # The annotate step writes to the Run log (thread_log): no background proposal opens a
    # second change set beside save's; both would be titled "…, from step <key>".
    listed = demo.world.client.get(
        f"/api/projects/{demo.project_id}/content/change-sets", headers=demo.world.headers
    ).json()
    from_steps = [
        str(at(found, "change_set_id"))
        for found in listed
        if ", from step " in str(at(found, "title"))
    ]
    assert from_steps == [change_set], "save's change set is the only one the Run opened"
    assert at(done, "workflow") == project.library_reference(ANNOTATION)


def test_modelling_mode_new_merges_the_model_with_the_reviewed_questions(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """Annotation mode's part runs first; the questions are drafted from the intent,
    consolidated and checked; term candidates, equivalent terms, the slice and similar examples
    follow; the agent proposes a new class, the entry's example and the coverage record naming
    the consolidated question into the questions' change set; the coverage step and then the
    checks run; the curator talks with the agent once, which reruns it, the coverage step and
    the checks; one curator merge saves the model, the questions and the record together (0.4,
    L-A, D4, D5). The final review is the only person stop after the intent, and it shows the
    annotations, their check and the question flags (D6 (b); Johannes, 4 Nov 06:51: "only the
    very last gate for the datamodel merge waits for a curator")."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(MODELLING, "Model Ortwin's entry")
        go_live(demo, thread)
        answer(demo, thread, "annotation.intent", comment=INTENT)
        annotate = after_examples(demo, connector, "annotation.examples.")
        mark(demo, connector, annotate, "annotation.annotate", MARKS)
        drafted = draft_questions(demo, connector, thread, tmp_path)
        candidates = demo.next_start(connector)
        assert at(candidates, "step_key") == "term_candidates"
        finish_tool(connector, candidates, {"candidates": CANDIDATES})
        propose = after_examples(demo, connector, "equivalent_terms.", "examples.")
        example = propose_into(demo, connector, propose, drafted)
        proposing = input_text(requested(demo, thread, "turn_requested", "propose"))
        first = consolidate(demo, connector, "coverage", tmp_path)
        report = as_object(at(step_outputs(demo, thread, "check")["report"], "value"))
        shown = shown_inputs(demo, thread, "review")
        talked = _talk_once(demo, connector, thread, drafted, example)
        second = consolidate(demo, connector, "coverage", tmp_path)
        rechecked = as_object(at(step_outputs(demo, thread, "check")["report"], "value"))
        # The drafted question is new, so it checks nothing yet: the curator acknowledges that
        # (D-2) when merging it with the model.
        merge_in_review(
            demo,
            thread,
            drafted.change_set,
            "The model answers the question.",
            unchecked_questions=True,
        )
        done = completed(demo, thread)

    assert person_stops(demo, thread) == {"annotation.intent", "review"}, "one stop, at the merge"
    assert shown == {"change_set", "annotations", "annotation_check", "question_flags"}
    _reads_the_raw_entry(proposing)
    assert drafted.change_set in proposing, "propose reads the consolidated questions"
    sliced = as_object(at(requested(demo, thread, "tool_turn_requested", "slice"), "run", "inputs"))
    assert "expanded" not in sliced, "the built-in slice reads raw text"
    assert "examples" in sliced, "and the similar examples, ranked before it (RT-3)"
    for consolidated in (first, second):
        inputs = as_object(at(request_of(consolidated.start), "inputs"))
        assert "coverage" not in inputs, "the record is no text in the answer (D4)"
        (record,) = (
            at(item, "content", "content")
            for item in each(inputs, "candidates", "value", "items")
            if at(item, "kind") == "artifact"
            and at(item, "content", "schema") == "dmw-question-coverage/1"
        )
        named = [at(row, "question") for row in each(record, "questions")]
        assert named == [drafted.question], "the coverage record names the reviewed question"
        assert "not_covered" not in compact_json_text(consolidated.written), consolidated.written
        assert at(consolidated.written, "consolidated", "edits") == [], "nothing to stage"
    assert talked, "the talk reran propose, then the coverage step and the checks"
    assert at(rechecked, "change_set_id") == drafted.change_set
    _saved_on_the_latest_head(demo, thread, drafted, second)
    view = demo.get(f"/content/change-sets/{drafted.change_set}")
    kinds = sorted(str(at(item, "kind")) for item in each(view, "items"))
    assert kinds == [
        "artifact",
        "artifact",
        "competency_question",
        "few_shot_example",
        "ontology_module",
    ], kinds
    schemas = sorted(
        str(at(item_made(demo, item), "definition", "schema"))
        for item in each(view, "items")
        if at(item, "kind") == "artifact"
    )
    assert schemas == [ANNOTATION_SET, "dmw-question-coverage/1"], "annotations and record"
    assert at(view, "change_set", "state") == "merged", "everything merged together (D1)"
    assert (at(report, "change_set_id"), at(report, "status")) == (
        drafted.change_set,
        CheckStatus.PASSED,
    )
    assert at(done, "workflow") == project.library_reference(MODELLING)


def _saved_on_the_latest_head(
    demo: Demo, thread: str, drafted: Drafted, after_talk: Consolidated
) -> None:
    """Save puts the reviewed set in the questions' change set, and the talk reran it on
    propose's new head: the coverage step after the talk reads the head that save's rerun gave,
    which holds the set (save_annotations S1: a rerun on a given change set)."""
    saved = step_outputs(demo, thread, "save")["change_set"]
    assert at(saved, "change_set_id") == drafted.change_set, "the set is saved with the model"
    reread = input_value(after_talk.start, "candidates")
    assert at(reread, "head") == at(saved, "head"), "coverage reads save's latest head"
    schemas = [
        at(item, "content", "schema")
        for item in each(reread, "items")
        if at(item, "kind") == "artifact"
    ]
    assert ANNOTATION_SET in schemas, "the set is in the head coverage reads after the talk"


def _talk_with_the_annotator(demo: Demo, connector: WebSocketTestSession, thread: str) -> None:
    """The curator talks with the agent from the waiting review (E2): the request reaches the
    annotate step through save, a tool step between them (talk_turns.reviewed_agent_turn), and
    its rerun marks persons only."""
    review = waiting_step(demo, thread)
    assert at(review, "step_key") == "review"
    demo.post(
        f"/threads/{thread}/talks",
        {
            "review_entry": review["request_entry"],
            "request": "Mark the persons only.",
            "client_request_id": f"talk-{thread}",
        },
    )
    mark(demo, connector, demo.next_start(connector), "annotation.annotate", REVISED_MARKS)
    # Save reruns on the server; the review asks again once it has, on save's new head.
    renewed_step(demo, thread, review["request_entry"])


def _reads_the_raw_entry(text: str) -> None:
    """An agent's prompt holds the raw entry and the research intent, never the expanded
    reading (WI-4.2, R4)."""
    raw, written_out = ABBREVIATION
    assert raw in text, "the raw entry"
    assert written_out not in text, "no written-out abbreviations reach the agent"
    assert INTENT in text, "the research intent, as instruction"


def _talk_once(
    demo: Demo,
    connector: WebSocketTestSession,
    thread: str,
    drafted: Drafted,
    example: tuple[str, str],
) -> bool:
    """The curator talks with the agent from the waiting review (E2, WI-10.4): the agent's step
    runs again in its session and revises the example in the same change set, whose coverage
    record stays; the coverage step and the checks run again after it. Whether the rerun was a
    talk of propose."""
    review = waiting_step(demo, thread)
    assert at(review, "step_key") == "review"
    demo.post(
        f"/threads/{thread}/talks",
        {
            "review_entry": review["request_entry"],
            "request": "Name him as the register writes him.",
            "client_request_id": f"talk-{thread}",
        },
    )
    rerun = demo.next_start(connector)
    assert at(rerun, "step_key") == "propose", "the talk reruns the agent behind the review"
    accept_turn(connector, rerun)
    item_id, version = example
    head = str(demo.api.review(drafted.change_set).review.head)
    revised: JsonValue = {**EXAMPLE.content, "name": "Ortwinus Fabelmann, reviewed"}
    # `based_on` is the Git object ID of the version replaced, the part after `@`.
    based_on = version.split("@")[1]
    edits: list[JsonValue] = [
        {"operation": "replace", "item_id": item_id, "content": revised, "based_on": based_on}
    ]
    proposed = call(
        demo,
        rerun,
        "propose_change_set",
        {
            "title": "Model Ortwin",
            "change_set_id": drafted.change_set,
            "expected_head": head,
            "edits": edits,
        },
    )
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, rerun, "Named him as written.")
    return at(requested(demo, thread, "turn_requested", "propose"), "talk") is not None


RUNS: Final = {
    ANNOTATION_PART: test_annotate_the_entry_part_annotates_the_raw_entry_for_the_research_intent,
    ANNOTATION: test_annotation_mode_new_saves_the_annotation_set_its_curator_reviews,
    MODELLING: test_modelling_mode_new_merges_the_model_with_the_reviewed_questions,
}
"""Each library Workflow the tests here run, with the test that runs it."""
