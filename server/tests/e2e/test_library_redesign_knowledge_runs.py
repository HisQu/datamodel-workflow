"""The redesigned knowledge-work roots of section 0.4 (docs/workflow-design-proposal.md; Johannes,
2 Nov 2026, about 19:23: "I take all recommendations"), each run end to end in a project that
pins the library (`library_project.py`), beside the current roots, which keep running unchanged
(0.2). Each test starts one new Workflow on the project's entry, runs every step with the fake
connector over the real API, answers as the person where a step asks one, and checks what 0.4
specifies: agents read the raw text and never the abbreviations written out (WI-4.2); the
extraction proposes ABox only, every statement with its passage; one accept decision for a vita
in one unit (0.4 note); the guideline is merged without any agent call (loop L-C). Fictional
data only."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.project import OntologyModuleContent
from dmw.kernel.checks import CheckStatus
from dmw.kernel.json_forms import jcs_text
from tests.api.library_extraction import extractions, finish_tool, merge_reviewed
from tests.api.routes.data.test_instance_data_routes import PREFIX_LINES, _statement
from tests.api.routes.threads.test_threads_routes import _tool
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    attach,
    call,
    completed,
    finish_agent,
    input_text,
    inputs_read,
    merge_in_review,
    payload_of,
    payloads,
    person_request,
    requested,
    run_when_due,
    step_outputs,
)
from tests.e2e.library_project import (
    ABBREVIATION,
    EXAMPLE,
    current_connector,
    declared_outputs,
    pinned_project,
    recorded_kinds,
    run_shipped_tool,
    step_definition,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES
from tests.support import at, each, workflow_of

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration

EXTRACTION: Final = "01a19d9d-f145-73fd-a634-1778639ef92f"
"""Extraction: extract instance data (new): plan, review the plan, run the units on request,
assemble, check and review the vita."""
UNIT: Final = "01a19d9d-f145-73fd-a634-177940a5c90e"
"""Extraction: extract a unit's instance data (new), the Workflow each unit runs."""
GUIDELINE: Final = "01a19d9d-f145-73fd-a634-177aabb090ce"
"""Build the annotation guideline (new)."""
ORTWIN: Final = 'entity:ortwin a ex:Person ; ex:name "Ortwin Fabelmann" .'
INTENT: Final = "Who asks for which benefice, and where."
"""The research intent a person gives the Extraction (R4)."""
PERSON: Final = f"{FICTIONAL_NAMESPACE}Person"
COVERAGE_REPORT: Final[dict[str, JsonValue]] = {
    "status": "failed",
    "summary": "0 of 1 trigger phrases occur in 2 text units read.",
    "misses": [{"term": PERSON, "trigger": "petitioner"}],
    "found": [],
}
MISSES: Final[list[JsonValue]] = [
    {"ref": PERSON, "refers_to": "term", "label": "petitioner", "score": 0}
]
_DISJOINT: Final[JsonValue] = {
    "operation": "create",
    "content": OntologyModuleContent(
        kind="ontology_module",
        name="Fictional disjointness",
        turtle=PREFIXES + "ex:Monastery owl:disjointWith ex:Person .\n",
    ).model_dump(mode="json"),
}
"""A module that makes a person who is also a monastery a contradiction (loop L-B)."""


def test_guideline_new_checks_raw_coverage_and_merges_without_an_agent(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """0.4: render, trigger coverage on the raw corpus, check, review, merge. There are no
    examples and no agent, so the review offers no talk and the Run makes no agent turn (L-C:
    "the guideline is merged without any agent call")."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(GUIDELINE, "Build the annotation guideline, new")
        render = attach(demo, thread, connector)
        assert at(render, "step_key") == "render"
        run_shipped_tool(connector, render, "render-annotation-guideline.mjs", tmp_path)
        coverage = _tool_turn(demo, connector, "coverage")
        sent = as_object(at(coverage, "tool", "inputs"))
        finish_tool(
            connector,
            coverage,
            {"misses": ("item_refs", MISSES), "report": ("check_report", COVERAGE_REPORT)},
        )
        report = as_object(at(step_outputs(demo, thread, "check")["report"], "value"))
        proposed = str(at(step_outputs(demo, thread, "render")["result"], "change_set_id"))
        merge_in_review(demo, thread, proposed, "The guideline follows the label list.")
        done = completed(demo, thread)

    assert set(sent) == {"corpus", "properties", "terms"}, "the raw corpus, no written-out text"
    assert at(sent, "corpus", "value", "format") == "dmw-source-scope/1", "the corpus by reference"
    read = inputs_read(requested(demo, thread, "tool_turn_requested", "coverage"))
    assert read["properties"] == [project.own("term_properties")]
    covered = step_outputs(demo, thread, "coverage")
    assert recorded_kinds(covered) == declared_outputs(GUIDELINE, "coverage")
    assert (at(covered["report"], "value"), at(covered["misses"], "value")) == (
        COVERAGE_REPORT,
        MISSES,
    ), "the misses are shown for review, never acted on"
    assert (at(report, "change_set_id"), at(report, "status")) == (proposed, CheckStatus.PASSED)
    view = demo.get(f"/content/change-sets/{proposed}")
    (item,) = each(view, "items")
    guideline = project.roles["annotation_guideline"]
    assert (at(item, "item_id"), at(view, "change_set", "state")) == (guideline, "merged")
    assert demo.reference(guideline) == at(item, "new"), "merged into the latest model version"
    assert payloads(demo, thread, "turn_requested") == [], "no agent call"
    response = step_definition(GUIDELINE, "review").definition.response
    assert getattr(response, "talk", None) is None, "no agent, so no talk with one"
    assert at(done, "workflow") == project.library_reference(GUIDELINE)


def test_extract_a_unit_new_reads_the_raw_unit_and_its_examples_then_checks_and_reviews(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """0.4, step 3's unit run on its own: the slice of the raw unit, similar ABox examples,
    the extraction (raw text, ABox only, a passage for every statement), its check and the unit
    review with Talk with the agent. The reviewed result is the unit's final instance data."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    example = demo.reference(EXAMPLE.item_id)
    ranking: list[JsonValue] = [{"ref": example, "score": 0.91, "refers_to": "item"}]
    with current_connector(library_world) as connector:
        thread = project.start(UNIT, "Extract Ortwin's unit")
        extract = _examples_ranked(demo, connector, attach(demo, thread, connector), ranking)
        assert at(extract, "step_key") == "extract"
        _submit(demo, connector, extract, [_statement(ORTWIN, "head", "Ortwin Fabelmann")])
        extracted = step_outputs(demo, thread, "extract")["result"]
        report = as_object(at(step_outputs(demo, thread, "check")["report"], "value"))
        asked = person_request(demo, thread, "unit_review")
        (shown,) = (at(given, "value") for given in each(asked, "inputs"))
        review = answer(demo, thread, "unit_review", result=shown, comment="Exact.")
        done = completed(demo, thread)

    given = input_text(requested(demo, thread, "turn_requested", "extract"))
    assert "Sonstwo" in given, "the raw unit, which no example holds"
    assert ABBREVIATION[1] not in given, "no abbreviation written out reaches the agent"
    selected = str(at(step_outputs(demo, thread, "context")["slice"], "value"))
    assert selected in given, "the slice the context step selected"
    assert str(EXAMPLE.content["input_text"]) in given, "the ranked example, raw"
    assert recorded_kinds(step_outputs(demo, thread, "check")) == declared_outputs(UNIT, "check")
    assert at(report, "status") == CheckStatus.PASSED, "the checked unit"
    assert at(shown, "statements") == at(extracted, "statements"), "the review shows the result"
    response = step_definition(UNIT, "unit_review").definition.response
    assert getattr(response, "talk", None) is not None, "the unit review offers the talk"
    reviewed = as_object(payload_of(demo, thread, review)["result"])
    triples = [str(t) for s in each(reviewed, "statements") for t in each(s, "triples")]
    assert any("Ortwin Fabelmann" in triple for triple in triples), "the reviewed unit"
    assert all(each(s, "evidence") for s in each(reviewed, "statements")), "a passage each"
    assert at(done, "workflow") == project.library_reference(UNIT)


def test_extraction_new_plans_runs_its_unit_and_accepts_the_vita_in_one_decision(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """0.4 Extraction: the plan is reviewed, its units run on request as Runs of the unit
    Workflow the step pins, the vita is assembled, checked and accepted. A vita in one unit is
    decided once: the unit's own review is skipped and the vita review is the decision. Loop
    L-B: a deliberately inconsistent ABox (a person who is also a monastery, which the data
    model declares disjoint) is blocked before acceptance (WI-8.3); the agent corrects it."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    merge_reviewed(library_world, "Persons are not monasteries", [_DISJOINT])
    demo = project.demo
    example = demo.reference(EXAMPLE.item_id)
    ranking: list[JsonValue] = [{"ref": example, "score": 0.91, "refers_to": "item"}]
    with current_connector(library_world) as connector:
        thread = project.start(EXTRACTION, "Extract Ortwin's vita")
        answer(demo, thread, "intent", comment=INTENT)
        asked = person_request(demo, thread, "review_plan")
        (plan,) = (at(given, "value") for given in each(asked, "inputs"))
        answer(demo, thread, "review_plan", result=plan, comment="One unit.")
        run_when_due(demo, thread, "run_units")
        extract = _examples_ranked(demo, connector, demo.next_start(connector), ranking)
        assert at(extract, "step_key") == "extract"
        unit_run = str(at(extract, "thread_id"))
        accept_turn(connector, extract)
        inconsistent = [_statement(f"{ORTWIN} entity:ortwin a ex:Monastery .", "head", "Ortwin")]
        refused = _tool(
            demo.world,
            demo.token(extract),
            "submit_instance_data",
            {"prefixes": PREFIX_LINES, "statements": inconsistent},
        )
        call(
            demo,
            extract,
            "submit_instance_data",
            {
                "prefixes": PREFIX_LINES,
                "statements": [_statement(ORTWIN, "head", "Ortwin Fabelmann")],
            },
        )
        finish_agent(connector, extract, "Submitted the statements.")
        assembly = as_object(at(step_outputs(demo, thread, "assemble")["assembly"], "value"))
        report = as_object(at(step_outputs(demo, thread, "check_vita")["report"], "value"))
        answer(demo, thread, "review_vita", choice="accept", comment="The vita is complete.")
        done = completed(demo, thread)

    assert refused["isError"] is True, "the inconsistent ABox is refused, never recorded"
    problems = str(at(refused, "structuredContent", "problem", "details", "problems"))
    assert "Contradiction" in problems, problems
    assert "disjoint" in problems, problems
    planned = step_outputs(demo, thread, "plan")
    assert recorded_kinds(planned) == declared_outputs(EXTRACTION, "plan")
    ran = step_outputs(demo, thread, "run_units")
    assert recorded_kinds(ran) == declared_outputs(EXTRACTION, "run_units")
    (unit,) = each(ran["units"], "value")
    assert str(at(unit, "ref")).startswith(f"{unit_run}#"), "the unit Run's final output"
    assert workflow_of(demo.get(f"/threads/{unit_run}")) == project.library_reference(UNIT)
    given = input_text(requested(demo, unit_run, "turn_requested", "extract"))
    assert ABBREVIATION[1] not in given, "the unit's agent reads the raw text"
    assert INTENT in given, "the research intent reaches each unit's agent (R4)"
    asked_there = payloads(demo, unit_run, "human_step_requested")
    reviews = [request for request in asked_there if request.get("step_key") == "unit_review"]
    assert reviews == [], "a vita in one unit: the vita review is the one decision"
    assert at(assembly, "content", "content", "complete") is True
    assert at(report, "status") == CheckStatus.PASSED, "the assembled vita, checked"
    records = extractions(library_world)
    accepted = [str(at(record, "facts")) for record in records if at(record, "state") == "accepted"]
    assert any("Ortwin Fabelmann" in facts for facts in accepted), "the vita, accepted"
    assert at(done, "workflow") == project.library_reference(EXTRACTION)


def _examples_ranked(
    demo: Demo,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    ranking: list[JsonValue],
) -> dict[str, JsonValue]:
    """The tool turns of the `examples` sub-Workflow, from `start` on, each finished with
    outputs of the kinds its tool declares: an index the host's PC keeps, and `ranking` for the
    ranked examples; the first turn after them."""
    made: dict[str, JsonValue] = {"derived": _index(["ortwin"]), "item_refs": ranking}
    while str(at(start, "step_key")).startswith("examples."):
        declared = as_object(at(start, "tool", "outputs"))
        kinds = {name: str(at(output, "kind")) for name, output in declared.items()}
        finish_tool(connector, start, {name: (kind, made[kind]) for name, kind in kinds.items()})
        start = demo.next_start(connector)
    return start


def _submit(
    demo: Demo,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    statements: list[JsonValue],
) -> None:
    """The extracting agent submits `statements` as instance data and finishes."""
    accept_turn(connector, start)
    call(demo, start, "submit_instance_data", {"prefixes": PREFIX_LINES, "statements": statements})
    finish_agent(connector, start, "Submitted the statements.")


def _tool_turn(demo: Demo, connector: WebSocketTestSession, step_key: str) -> dict[str, JsonValue]:
    """The Run's next turn, a tool turn of `step_key`."""
    start = demo.next_start(connector)
    assert (at(start, "step_key"), at(start, "route", "kind")) == (step_key, "tool_runtime")
    return start


def _index(keys: list[str]) -> dict[str, JsonValue]:
    """An embedding index the host's PC keeps: its manifest, and the manifest's digest as its
    identity (`embed_units`)."""
    manifest: dict[str, JsonValue] = {
        "format": "embedding-index/1",
        "document_count": len(keys),
        "candidates": [{"key": key} for key in keys],
    }
    digest = "sha256:" + hashlib.sha256(jcs_text(manifest).encode()).hexdigest()
    return {"kind": "embedding-index/1", "digest": digest, "manifest": manifest}


RUNS: Final = {
    GUIDELINE: test_guideline_new_checks_raw_coverage_and_merges_without_an_agent,
    UNIT: test_extract_a_unit_new_reads_the_raw_unit_and_its_examples_then_checks_and_reviews,
    EXTRACTION: test_extraction_new_plans_runs_its_unit_and_accepts_the_vita_in_one_decision,
}
"""Each library Workflow the tests here run, with the test that runs it."""
