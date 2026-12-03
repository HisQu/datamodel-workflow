"""The steps of a Modelling mode Run that the library's run tests share, nested or not: draft
the questions, propose into their change set, consolidate, and finish tool turns with empty
outputs. Each takes the step keys' `prefix` where a Workflow nests Modelling mode as a part.
Fictional entries, terms and questions only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from tests.api.library_extraction import finish_tool
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    call,
    finish_agent,
    go_live,
    input_text,
    merge_in_review,
    requested,
    step_outputs,
)
from tests.e2e.acceptance_script import mark
from tests.e2e.library_project import (
    EXAMPLE,
    run_output_kinds,
    run_shipped_tool,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.e2e.acceptance_demo import Demo


INTENT: Final = "Which benefices does Ortwin petition for, and who petitions on his behalf?"
MARKS: Final = (("head", "Ortwin Fabelmann", "person"), ("subentry.1", "Sonstwo", "place"))
"""What the annotating agent marks in the entry: segment path, quote and label."""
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


@dataclass(frozen=True, slots=True)
class Drafted:
    change_set: str
    question: str
    """The drafted question's item ID, which the coverage record names."""


@dataclass(frozen=True, slots=True)
class Consolidated:
    start: dict[str, JsonValue]
    written: dict[str, JsonValue]


def draft_questions(
    demo: Demo, connector: WebSocketTestSession, thread: str, folder: Path, prefix: str = ""
) -> Drafted:
    """Draft the questions, nested: the agent drafts one question from the intent its prompt
    holds (ADR-0043 acceptance 16); the shipped consolidation tool consolidates it with the
    data model's; the checks run. No person reviews it here: the final review does (D6 (b))."""
    draft = demo.next_start(connector)
    assert at(draft, "step_key") == f"{prefix}questions.draft"
    assert INTENT in input_text(
        requested(demo, thread, "turn_requested", f"{prefix}questions.draft")
    )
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
    consolidate(demo, connector, f"{prefix}questions.consolidate", folder)
    step_outputs(demo, thread, f"{prefix}questions.check")
    (made,) = each(proposed, "items")
    return Drafted(str(proposed["change_set_id"]), str(at(made, "item_id")))


def coverage_record(demo: Demo, question: str) -> JsonValue:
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


def propose_into(
    demo: Demo,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    drafted: Drafted,
    prefix: str = "",
) -> tuple[str, str]:
    """The modelling agent adds a new class, the entry's example and the coverage record to the
    questions' change set (propose_change_set, its ID and head); the example's ID and version."""
    assert at(start, "step_key") == f"{prefix}propose"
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
        coverage_record(demo, drafted.question),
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


def consolidate(
    demo: Demo, connector: WebSocketTestSession, step_key: str, folder: Path
) -> Consolidated:
    """The connector runs the shipped consolidation tool on what the server sent it."""
    start = demo.next_start(connector)
    assert at(start, "step_key") == step_key, start
    written = run_shipped_tool(
        demo.world.client, connector, start, "consolidate-competency-questions.py", folder
    )
    return Consolidated(start, written)


def after_examples(
    demo: Demo, connector: WebSocketTestSession, *prefixes: str
) -> dict[str, JsonValue]:
    """Finish every tool turn of the steps under `prefixes` (a sub-Workflow such as Select
    similar examples, whose pool starts empty: 0.5) with empty outputs of the kinds each turn
    declares; the next turn's start after them."""
    while True:
        start = demo.next_start(connector)
        if not any(str(at(start, "step_key")).startswith(prefix) for prefix in prefixes):
            return start
        finish_empty(demo, connector, start)


def finish_empty(demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]) -> None:
    empty: dict[str, JsonValue] = {
        "item_refs": [],
        "text": "",
        "text_units": [],
        "derived": {"kind": "embedding-index/1", "digest": "sha256:" + "0" * 64, "manifest": {}},
    }
    kinds = run_output_kinds(demo, start)
    finish_tool(connector, start, {name: empty.get(kind, {}) for name, kind in kinds.items()})


def model_through_the_review(
    demo: Demo, connector: WebSocketTestSession, thread: str, folder: Path, prefix: str = ""
) -> Drafted:
    """A started Modelling mode Run, with its keys under `prefix` where a Workflow nests it, up
    to the curator's merge in its review: the intent, the annotations, one drafted question, the
    term candidates, the proposal into the questions' change set, its coverage and checks."""
    go_live(demo, thread)
    answer(demo, thread, f"{prefix}annotation.intent", comment=INTENT)
    annotate = after_examples(demo, connector, f"{prefix}annotation.examples.")
    mark(demo, connector, annotate, f"{prefix}annotation.annotate", MARKS)
    drafted = draft_questions(demo, connector, thread, folder, prefix=prefix)
    candidates = demo.next_start(connector)
    assert at(candidates, "step_key") == f"{prefix}term_candidates"
    finish_tool(connector, candidates, {"candidates": CANDIDATES})
    propose = after_examples(demo, connector, f"{prefix}equivalent_terms.", f"{prefix}examples.")
    propose_into(demo, connector, propose, drafted, prefix=prefix)
    consolidate(demo, connector, f"{prefix}coverage", folder)
    merge_in_review(
        demo,
        thread,
        drafted.change_set,
        "The model answers the question.",
        f"{prefix}review",
        unchecked_questions=True,
    )
    return drafted
