"""The redesigned Annotation mode and Modelling mode run end to end in a project that pins the
library, side by side with the roots they derive from (docs/workflow-design-proposal.md 0.2 to
0.4; Johannes, 2 Nov 2026: "I take all recommendations", and his correction that competency
questions come from his intent before modelling). Each test starts one new root on the
project's entry, runs every step with the fake connector over the real API, answers as the
person where a step asks one, and checks what review loop L-A (0.7) checks: the agents read the
raw entry and the research intent, never the written-out abbreviations; the modelling agent
reads the reviewed questions and adds its model to their change set, with its coverage record
as an artifact there (D4); the one merge saves the model, the questions and the record
together. Fictional data only."""

from __future__ import annotations

from dataclasses import dataclass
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
    last_result,
    merge_in_review,
    requested,
    step_outputs,
    waiting_step,
)
from tests.e2e.acceptance_script import mark
from tests.e2e.library_project import (
    ABBREVIATION,
    EXAMPLE,
    current_connector,
    pinned_project,
    run_shipped_tool,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration

ANNOTATION: Final = "01a19d9d-f145-73fd-a634-17761e41772b"
"""Annotation mode: annotate the entry (new): its part, then save, review and merge."""
ANNOTATION_PART: Final = "01a1a0df-4f92-7311-89c3-39c8e93fc9df"
"""Annotation mode: annotate the entry (part), which the two roots nest."""
ANNOTATION_SET: Final = "dmw-annotation-set/1"
MODELLING: Final = "01a19d9d-f145-73fd-a634-17772b1ec490"
"""Modelling mode: annotate and model (new), which runs it as its first part `annotation`."""
OLD_ANNOTATION: Final = "01a19cb5-642f-75be-9be3-20a90ebb1882"
OLD_MODELLING: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
INTENT: Final = "Which benefices does Ortwin petition for, and who petitions on his behalf?"
MARKS: Final = (("head", "Ortwin Fabelmann", "person"), ("subentry.1", "Sonstwo", "place"))
"""What the annotating agent marks in the entry: segment path, quote and label."""
COMMENT: Final = "Sonstwo is where he asks for the benefice."
CANDIDATES: Final = "Ortwin Fabelmann: ex:Person (label match)."
QUESTION: Final = "Which persons does the register name?"
MODULE: Final = "019a0000-0000-7000-8000-000000000108"
"""The project's own ontology module (role `released_module`), which the agent patches."""
PARISH: Final = (
    f"@prefix ex: <{FICTIONAL_NAMESPACE}> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    "@prefix dmwt: <https://w3id.org/hisqu/dmw/terms#> .\n"
    'ex:Parish a owl:Class ; rdfs:label "Parish"@en ;\n'
    '    dmwt:noReferenceMatch "The fictional taxonomy names no parishes."@en .\n'
)
"""The new class the modelling agent proposes, aligned as the module's own terms are."""


def test_annotate_the_entry_part_annotates_the_raw_entry_for_the_research_intent(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """Annotation mode's part (0.4 steps 1 to 4), which Annotation mode (new) and Modelling mode
    (new) nest: the person states the research intent; similar annotated examples are selected
    (the pool starts empty, 0.5); the agent, started on its own (5A), annotates the raw entry
    with the intent as its instruction; the annotations are checked; a participant reviews
    them. The part saves nothing: the Workflow that nests it does (D1 corrected)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(ANNOTATION_PART, "Annotate Ortwin's entry (part)")
        go_live(demo, thread)
        answer(demo, thread, "intent", comment=INTENT)
        annotate = _after_examples(demo, connector, "examples.")
        mark(demo, connector, annotate, "annotate", MARKS)
        answer(
            demo, thread, "review_annotations", result=last_result(demo, thread), comment=COMMENT
        )
        done = completed(demo, thread)

    _reads_the_raw_entry(input_text(requested(demo, thread, "turn_requested", "annotate")))
    checked = step_outputs(demo, thread, "check_annotations")["report"]
    assert at(checked, "value", "status") == "pass", "spans and labels checked before review"
    assert at(done, "workflow") == project.library_reference(ANNOTATION_PART)


def test_annotation_mode_new_saves_the_reviewed_annotation_set(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """0.4, Annotation mode step 5 and D1 corrected (L-B, 3 Nov): run on its own, Annotation mode
    (new) ends with the reviewed set saved. Its part annotates and a participant reviews; the
    save step puts the reviewed set, as an annotation-set artifact, in a change set; a curator
    reviews and merges it. The old Annotation mode stays in the library beside it (0.2)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(ANNOTATION, "Annotate and save Ortwin's entry (new)")
        go_live(demo, thread)
        answer(demo, thread, "annotation.intent", comment=INTENT)
        annotate = _after_examples(demo, connector, "annotation.examples.")
        mark(demo, connector, annotate, "annotation.annotate", MARKS)
        answer(
            demo,
            thread,
            "annotation.review_annotations",
            result=last_result(demo, thread),
            comment=COMMENT,
        )
        saved = step_outputs(demo, thread, "save")["change_set"]
        change_set = str(at(saved, "change_set_id"))
        merge_in_review(demo, thread, change_set, "The annotations stand as reviewed.")
        done = completed(demo, thread)

    view = demo.get(f"/content/change-sets/{change_set}")
    assert at(view, "change_set", "state") == "merged", "the reviewed set is saved"
    (item,) = each(view, "items")
    definition = at(item_made(demo, item), "definition")
    assert at(definition, "schema") == ANNOTATION_SET
    marks = [
        (at(mark, "label"), at(mark, "quote"))
        for mark in each(definition, "content", "annotations")
    ]
    assert marks == [(label, quote) for _, quote, label in MARKS], "the set as reviewed"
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
    assert project.library_reference(OLD_ANNOTATION), "the old root runs beside it"


def test_modelling_mode_new_merges_the_model_with_the_reviewed_questions(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """Annotation mode (new) runs first; the questions are drafted from the intent,
    consolidated, checked and confirmed by a person; term candidates, equivalent terms, the
    slice and similar examples follow; the agent proposes a new class, the entry's example and
    the coverage record naming the reviewed question into the questions' change set; the
    coverage step and then the checks run; the curator talks with the agent once, which reruns
    it, the coverage step and the checks; one curator merge saves the model, the questions and
    the record together (0.4, L-A, D4, D5)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(MODELLING, "Model Ortwin's entry (new)")
        go_live(demo, thread)
        answer(demo, thread, "annotation.intent", comment=INTENT)
        annotate = _after_examples(demo, connector, "annotation.examples.")
        mark(demo, connector, annotate, "annotation.annotate", MARKS)
        answer(
            demo,
            thread,
            "annotation.review_annotations",
            result=last_result(demo, thread),
            comment=COMMENT,
        )
        drafted = _draft_questions(demo, connector, thread, tmp_path)
        candidates = demo.next_start(connector)
        assert at(candidates, "step_key") == "term_candidates"
        finish_tool(connector, candidates, {"candidates": ("text", CANDIDATES)})
        propose = _after_examples(demo, connector, "equivalent_terms.", "examples.")
        example = _propose_into(demo, connector, propose, drafted)
        proposing = input_text(requested(demo, thread, "turn_requested", "propose"))
        first = _consolidate(demo, connector, "coverage", tmp_path)
        report = as_object(at(step_outputs(demo, thread, "check")["report"], "value"))
        talked = _talk_once(demo, connector, thread, drafted, example)
        second = _consolidate(demo, connector, "coverage", tmp_path)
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

    _reads_the_raw_entry(proposing)
    assert drafted.change_set in proposing, "propose reads the reviewed questions' change set"
    # The slice is a built-in: its request names what it runs on in `run`, not in a `tool`.
    sliced = requested(demo, thread, "tool_turn_requested", "slice")
    assert "expanded" not in as_object(at(sliced, "run", "inputs")), "the slice reads raw text"
    for consolidated in (first, second):
        inputs = as_object(at(consolidated.start, "tool", "inputs"))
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
    assert project.library_reference(OLD_MODELLING), "the old root runs beside it"


def _saved_on_the_latest_head(
    demo: Demo, thread: str, drafted: _Drafted, after_talk: _Consolidated
) -> None:
    """Save puts the reviewed set in the questions' change set, and the talk reran it on
    propose's new head: the coverage step after the talk reads the head that save's rerun gave,
    which holds the set (save_annotations S1: a rerun on a given change set)."""
    saved = step_outputs(demo, thread, "save")["change_set"]
    assert at(saved, "change_set_id") == drafted.change_set, "the set is saved with the model"
    reread = at(after_talk.start, "tool", "inputs", "candidates", "value")
    assert at(reread, "head") == at(saved, "head"), "coverage reads save's latest head"
    schemas = [
        at(item, "content", "schema")
        for item in each(reread, "items")
        if at(item, "kind") == "artifact"
    ]
    assert ANNOTATION_SET in schemas, "the set is in the head coverage reads after the talk"


def _reads_the_raw_entry(text: str) -> None:
    """An agent's prompt holds the raw entry and the research intent, never the expanded
    reading (WI-4.2, R4)."""
    raw, written_out = ABBREVIATION
    assert raw in text, "the raw entry"
    assert written_out not in text, "no written-out abbreviations reach the agent"
    assert INTENT in text, "the research intent, as instruction"


@dataclass(frozen=True, slots=True)
class _Drafted:
    change_set: str
    question: str
    """The drafted question's item ID, which the coverage record names."""


@dataclass(frozen=True, slots=True)
class _Consolidated:
    start: dict[str, JsonValue]
    written: dict[str, JsonValue]


def _draft_questions(
    demo: Demo, connector: WebSocketTestSession, thread: str, folder: Path
) -> _Drafted:
    """Draft the questions, nested: the agent drafts one question from the intent; the shipped
    consolidation tool consolidates it with the data model's; the checks run; a person confirms
    the change set without merging it."""
    draft = demo.next_start(connector)
    assert at(draft, "step_key") == "questions.draft"
    accept_turn(connector, draft)
    question: JsonValue = {
        "kind": "competency_question",
        "question": QUESTION,
        "sparql": None,
        "example_answer": None,
        "expected_result": None,
        "inference": "owl_2_rl",
        "tags": ["not-checked"],
    }
    edits: list[JsonValue] = [{"operation": "create", "content": question}]
    proposed = call(demo, draft, "propose_change_set", {"title": "Questions", "edits": edits})
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, draft, "Drafted one question from the intent.")
    _consolidate(demo, connector, "questions.consolidate", folder)
    step_outputs(demo, thread, "questions.check")
    drafted = step_outputs(demo, thread, "questions.draft")["result"]
    answer(demo, thread, "questions.review", result=drafted, comment="Fine.")
    (made,) = each(proposed, "items")
    return _Drafted(str(proposed["change_set_id"]), str(at(made, "item_id")))


def _coverage(demo: Demo, question: str) -> JsonValue:
    """The question coverage record the modelling agent adds to its change set (0.4 step 8,
    D4): an artifact of schema `dmw-question-coverage/1` naming the reviewed question."""
    row: JsonValue = {
        "question": question,
        "text": QUESTION,
        "origin": "reviewed",
        "answer": "answers",
        "by": ["ex:Person"],
        "argument": "Ortwin is typed as a person.",
        "evidence": [{"segment": f"{demo.entry}#head", "quote": "Ortwin Fabelmann"}],
    }
    return {
        "operation": "create",
        "content": {
            "kind": "artifact",
            "name": "Question coverage",
            # PS-1: every process item version has a one-sentence description.
            "description": "The change answers which persons the register names.",
            "media_type": "application/json",
            "schema": "dmw-question-coverage/1",
            "derived_from": [demo.entry],
            "content": {"entries": [demo.entry], "questions": [row]},
        },
    }


def _propose_into(
    demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue], drafted: _Drafted
) -> tuple[str, str]:
    """The modelling agent adds a new class, the entry's example and the coverage record to the
    questions' change set (propose_change_set with its ID and head); the example's item ID and
    new version."""
    assert at(start, "step_key") == "propose"
    accept_turn(connector, start)
    head = str(demo.api.review(drafted.change_set).review.head)
    patch: JsonValue = {
        "operation": "patch_rdf",
        "kind": "ontology_module",
        "item_id": MODULE,
        "based_on": demo.reference(MODULE).split("@")[1],
        "add_turtle": PARISH,
        "remove_turtle": "",
    }
    example: JsonValue = {**EXAMPLE.content, "name": "Ortwin Fabelmann, reviewed"}
    edits: list[JsonValue] = [
        patch,
        {"operation": "create", "content": example},
        _coverage(demo, drafted.question),
    ]
    proposed = call(
        demo,
        start,
        "propose_change_set",
        {
            "title": "Model Ortwin",
            "change_set_id": drafted.change_set,
            "expected_head": head,
            "edits": edits,
        },
    )
    assert proposed["outcome"] == "proposed", proposed
    assert proposed["change_set_id"] == drafted.change_set, "into the questions' change set"
    finish_agent(connector, start, "Modelled the entry; the record names the question.")
    (made,) = (item for item in each(proposed, "items") if at(item, "kind") == "few_shot_example")
    return str(at(made, "item_id")), str(at(made, "new_version"))


def _talk_once(
    demo: Demo,
    connector: WebSocketTestSession,
    thread: str,
    drafted: _Drafted,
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


def _consolidate(
    demo: Demo, connector: WebSocketTestSession, step_key: str, folder: Path
) -> _Consolidated:
    """The connector runs the shipped consolidation tool on what the server sent it."""
    start = demo.next_start(connector)
    assert at(start, "step_key") == step_key, start
    written = run_shipped_tool(connector, start, "consolidate-competency-questions.py", folder)
    return _Consolidated(start, written)


def _after_examples(
    demo: Demo, connector: WebSocketTestSession, *prefixes: str
) -> dict[str, JsonValue]:
    """Finish every tool turn of the steps under `prefixes` (a sub-Workflow such as Select
    similar examples, whose pool starts empty: 0.5) with empty outputs of the kinds each turn
    declares; the next turn's start after them."""
    while True:
        start = demo.next_start(connector)
        if not any(str(at(start, "step_key")).startswith(prefix) for prefix in prefixes):
            return start
        _finish_empty(connector, start)


def _finish_empty(connector: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    outputs = as_object(at(start, "tool", "outputs"))
    empty: dict[str, JsonValue] = {
        "item_refs": [],
        "text": "",
        "text_units": [],
        "derived": {"kind": "embedding-index/1", "digest": "sha256:" + "0" * 64, "manifest": {}},
    }
    finish_tool(
        connector,
        start,
        {
            name: (str(at(output, "kind")), empty.get(str(at(output, "kind")), {}))
            for name, output in outputs.items()
        },
    )


RUNS: Final = {
    ANNOTATION_PART: test_annotate_the_entry_part_annotates_the_raw_entry_for_the_research_intent,
    ANNOTATION: test_annotation_mode_new_saves_the_reviewed_annotation_set,
    MODELLING: test_modelling_mode_new_merges_the_model_with_the_reviewed_questions,
}
"""Each library Workflow the tests here run, with the test that runs it."""
