"""The library's modelling Workflows run end to end in a project that pins the library
(`library_project.py`): Johannes keeps process changes with the process assistant "Ok but only
if the processes that are up now already proofed to work" (2 Nov 2026, 09:35,
docs/sources/johannes-intent-2026-10-26.md). Each test starts one library Workflow on the
project's entry, runs every step with the fake connector over the real API, answers as the
person where a step asks one, and checks that each step's output is what its definition says it
makes. A tool step whose tool reads only what the server sends runs the shipped tool; one that
reads the host's PC, a scope or an embedding model gets outputs of the kinds its tool declares,
and the test checks what the server froze for it and recorded from it. Fictional data only."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.checks import CheckStatus
from dmw.kernel.json_forms import jcs_text
from tests.api.library_extraction import finish_tool
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import (
    answer,
    as_object,
    attach,
    call,
    completed,
    finish_agent,
    go_live,
    input_text,
    inputs_read,
    item_made,
    last_result,
    merge_in_review,
    payload_of,
    proposed_from,
    requested,
    run_when_due,
    step_outputs,
    text_at,
)
from tests.e2e.acceptance_script import check_report, mark
from tests.e2e.library_project import (
    ABBREVIATION,
    EXAMPLE,
    PinnedProject,
    current_connector,
    declared_outputs,
    pinned_project,
    recorded_kinds,
    run_shipped_tool,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.support import at, each
from tests.threads.fictional_threads import LABELS

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.api.companion_captures_setup import SeededLibrary
    from tests.api.threads_setup import ApiWorld
    from tests.e2e.acceptance_demo import Demo

pytestmark = pytest.mark.mongo_integration

PREPARE: Final = "01a15806-d722-75c5-a78e-28bfc594d292"
SIMILAR: Final = "01a159eb-e1b1-76d3-b59a-d054324eba18"
EQUIVALENT: Final = "01a15be9-5843-739a-a993-1f42b251e033"
COVERAGE: Final = "01a15bda-5b8a-72f2-92e0-c51d3b1382e0"
GUIDELINE: Final = "01a15806-d722-75c5-a78e-28bb2699dcbe"
MODELLING: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
ANNOTATION: Final = "01a19cb5-642f-75be-9be3-20a90ebb1882"
"""Annotation mode: annotate the entry, which Modelling mode runs as its sub-Workflow
`annotation`."""
PERSON: Final = f"{FICTIONAL_NAMESPACE}Person"
MONASTERY: Final = f"{FICTIONAL_NAMESPACE}Monastery"
MODEL_TERMS: Final = {
    f"{FICTIONAL_NAMESPACE}{name}"
    for name in ("Person", "Monastery", "livesIn", "name", "Benefice")
}
"""The classes and properties of the project's two modules."""
MARKS: Final = (("head", "Ortwin Fabelmann", "person"), ("subentry.1", "Sonstwo", "place"))
"""What the modelling agent marks in the entry: segment path, quote and label."""
COMMENT: Final = "Sonstwo is where he asks for the benefice."
CANDIDATES: Final = "Ortwin Fabelmann: ex:Person (label match)."
"""What the term candidate tool writes for the reviewed annotations."""
PLAN: Final = "Model Ortwin as a person with his name; no new terms."


def test_prepare_the_entry_writes_out_its_abbreviations(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """The fake connector runs the library's own tool on the inputs the server sends it."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(PREPARE, "Prepare the entry")
        start = attach(demo, thread, connector)
        assert at(start, "step_key") == "expand"
        written = run_shipped_tool(connector, start, "expand-abbreviations.mjs", tmp_path)
        done = completed(demo, thread)

    read = inputs_read(requested(demo, thread, "tool_turn_requested", "expand"))
    assert read == {"table": [project.own("abbreviation_table")], "units": [demo.entry]}
    outputs = step_outputs(demo, thread, "expand")
    assert recorded_kinds(outputs) == declared_outputs(PREPARE, "expand")
    assert at(outputs["expanded"], "value") == written["expanded"]
    (unit,) = each(outputs["expanded"], "value")
    original = str(at(start, "tool", "inputs", "units", "value", 0, "text"))
    mapped = [
        (text_at(original, span, "original_"), text_at(str(at(unit, "text")), span, ""))
        for span in each(unit, "source_map")
    ]
    assert ABBREVIATION in mapped, "written out, with a map back to the original text"
    assert at(done, "workflow") == project.library_reference(PREPARE)


def test_select_similar_examples_ranks_the_accepted_examples(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    """0.4 after Johannes's 19:46 correction: per Run, eligible passes one pool's accepted
    examples on (its default pool, modelling, holds the project's one example; no annotation set
    is accepted yet), and rank ranks them by the corpus vectors "Embed the corpus" published;
    nothing is expanded or encoded in the Run. Each scope reaches the host by reference."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    example = project.demo.reference(EXAMPLE.item_id)
    with current_connector(library_world) as connector:
        thread = project.start(SIMILAR, "Select similar examples")
        go_live(demo, thread)
        eligible = _tool_turn(demo, connector, "eligible")
        pools = as_object(at(eligible, "tool", "inputs"))
        counts = {name: at(pools, name, "value", "unit_count") for name in pools}
        assert counts == {"annotation_sets": 0, "modelling_examples": 1, "abox_examples": 0}
        assert at(eligible, "tool", "parameters", "pool") == "modelling"
        candidates: JsonValue = [{"ref": example, "score": 0, "refers_to": "item"}]
        finish_tool(connector, eligible, {"candidates": ("item_refs", candidates)})
        rank = _tool_turn(demo, connector, "rank")
        assert at(rank, "tool", "inputs", "candidates", "value") == candidates
        ranking: JsonValue = [{"ref": example, "score": 0.91, "refers_to": "item"}]
        finish_tool(connector, rank, {"examples": ("item_refs", ranking), "note": ("text", "")})
        done = completed(demo, thread)

    for step_key, made in (("eligible", [candidates]), ("rank", [ranking, ""])):
        outputs = step_outputs(demo, thread, step_key)
        assert recorded_kinds(outputs) == declared_outputs(SIMILAR, step_key)
        assert [at(output, "value") for output in outputs.values()] == made
    assert at(done, "workflow") == project.library_reference(SIMILAR)


def test_match_equivalent_terms_fuses_the_dense_and_lexical_rankings(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    dense_ranking: JsonValue = [{"ref": PERSON, "score": 0.8}, {"ref": MONASTERY, "score": 0.2}]
    lexical_ranking: JsonValue = [{"ref": PERSON, "score": 3.5}]
    fused: JsonValue = [{"ref": PERSON, "score": 0.033}, {"ref": MONASTERY, "score": 0.016}]
    with current_connector(library_world) as connector:
        thread = project.start(EQUIVALENT, "Match equivalent terms")
        go_live(demo, thread)
        embed = _tool_turn(demo, connector, "embed")
        index = _index(["Person", "Monastery", "livesIn", "name"])
        finish_tool(connector, embed, {"index": ("derived", index)})
        dense = _tool_turn(demo, connector, "dense")
        assert at(dense, "tool", "inputs", "index", "value") == index
        finish_tool(connector, dense, {"ranking": ("item_refs", dense_ranking)})
        lexical = _tool_turn(demo, connector, "lexical")
        finish_tool(connector, lexical, {"ranking": ("item_refs", lexical_ranking)})
        fuse = _tool_turn(demo, connector, "fuse")
        given = {name: at(fuse, "tool", "inputs", name, "value") for name in ("first", "second")}
        assert given == {"first": dense_ranking, "second": lexical_ranking}
        finish_tool(connector, fuse, {"ranking": ("item_refs", fused)})
        done = completed(demo, thread)

    terms = at(embed, "tool", "inputs", "units", "value", "unit_count")
    assert terms == 5, "the classes and properties of the project's two modules"
    for step_key, made in (
        ("embed", index),
        ("dense", dense_ranking),
        ("lexical", lexical_ranking),
        ("fuse", fused),
    ):
        outputs = step_outputs(demo, thread, step_key)
        assert recorded_kinds(outputs) == declared_outputs(EQUIVALENT, step_key)
        assert [at(output, "value") for output in outputs.values()] == [made]
    assert at(done, "workflow") == project.library_reference(EQUIVALENT)


def test_check_trigger_coverage_reports_the_triggers_the_corpus_misses(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    report: JsonValue = {
        "status": "failed",
        "summary": "0 of 1 trigger phrases occur in 2 text units read.",
        "misses": [{"term": PERSON, "trigger": "petitioner"}],
        "found": [],
    }
    misses: JsonValue = [{"ref": PERSON, "refers_to": "term", "label": "petitioner", "score": 0}]
    with current_connector(library_world) as connector:
        thread = project.start(COVERAGE, "Check trigger coverage")
        go_live(demo, thread)
        coverage = _tool_turn(demo, connector, "coverage")
        sent = as_object(at(coverage, "tool", "inputs"))
        assert at(sent, "corpus", "value", "format") == "dmw-source-scope/1", "by reference"
        assert PERSON in {str(at(card, "iri")) for card in each(sent, "terms", "value")}
        finish_tool(
            connector,
            coverage,
            {"misses": ("item_refs", misses), "report": ("check_report", report)},
        )
        done = completed(demo, thread)

    read = inputs_read(requested(demo, thread, "tool_turn_requested", "coverage"))
    assert read["properties"] == [project.own("term_properties")]
    outputs = step_outputs(demo, thread, "coverage")
    assert recorded_kinds(outputs) == declared_outputs(COVERAGE, "coverage")
    assert (at(outputs["misses"], "value"), at(outputs["report"], "value")) == (misses, report)
    assert at(done, "workflow") == project.library_reference(COVERAGE)


def test_build_the_annotation_guideline_merges_the_rendered_guideline(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """The fake connector runs the library's own render tool; the change set it proposes is
    checked, and the curator merges it in the review step."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(GUIDELINE, "Build the annotation guideline")
        render = attach(demo, thread, connector)
        assert at(render, "step_key") == "render"
        written = run_shipped_tool(
            connector, render, "render-annotation-guideline.mjs", tmp_path, held=True
        )
        report = check_report(demo, thread)
        proposed = str(at(step_outputs(demo, thread, "render")["result"], "change_set_id"))
        merge_in_review(demo, thread, proposed, "The guideline follows the label list.")
        done = completed(demo, thread)

    read = inputs_read(requested(demo, thread, "tool_turn_requested", "render"))
    assert (read["label_list"], read["properties"]) == (
        [project.own("label_list")],
        [project.own("term_properties")],
    )
    outputs = step_outputs(demo, thread, "render")
    assert recorded_kinds(outputs) == declared_outputs(GUIDELINE, "render") | {
        "result": "change_set"
    }
    view = demo.get(f"/content/change-sets/{proposed}")
    title = "Annotation guideline from the current label list and ontology"
    assert (at(view, "change_set", "title"), at(view, "change_set", "state")) == (title, "merged")
    (item,) = each(view, "items")
    guideline = project.roles["annotation_guideline"]
    assert (at(item, "item_id"), at(item, "change")) == (guideline, "modified")
    made = item_made(demo, item)
    saved = str(at(made, "definition", "content"))
    assert saved == at(written["guideline"], "content", "content"), "as the tool wrote it"
    for label in LABELS.labels:
        for part in (label.name, label.description, label.guidelines, *label.examples):
            assert part in saved, f"label {label.key}'s {part!r}, from the bound label list"
    # A proposed artifact derives from the Run's content version and every version its run
    # read (tool_proposals.py), the label list and term properties among them.
    used = at(requested(demo, thread, "tool_turn_requested", "render"), "versions_used")
    content_version = at(used, "content_version")
    read_by_inputs = {ref for use in each(used, "inputs") for ref in each(use, "references_read")}
    derived = set(each(made, "definition", "derived_from"))
    assert derived == {content_version, *read_by_inputs}, "the versions it was made from"
    assert {project.own("label_list"), project.own("term_properties")} <= derived
    assert demo.reference(guideline) == at(item, "new"), "merged into the latest model version"
    assert (at(report, "change_set_id"), at(report, "status")) == (proposed, CheckStatus.PASSED)
    merged = step_outputs(demo, thread, "merge")
    assert recorded_kinds(merged) == declared_outputs(GUIDELINE, "merge")
    assert at(done, "workflow") == project.library_reference(GUIDELINE)


def test_annotation_mode_proposes_the_reviewed_annotations_to_project_content(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """On its own, Annotation mode prepares the entry, annotates it with its abbreviations
    written out, and has a participant review the annotations; the review, the last of the
    chain, proposes them to project content as reviewed (D22 (3)). Johannes, 2 Nov 2026, 15:32:
    "Can we even make sure its a 'subworkflow' that can then be reused as part of the overall
    workflow" (docs/sources/johannes-intent-2026-10-26.md)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    with current_connector(library_world) as connector:
        thread = project.start(ANNOTATION, "Annotate Ortwin's entry")
        expand = attach(demo, thread, connector)
        assert at(expand, "step_key") == "prepare_subject.expand"
        run_shipped_tool(connector, expand, "expand-abbreviations.mjs", tmp_path, held=True)
        mark(demo, connector, demo.next_start(connector), "annotate", MARKS)
        review = answer(
            demo, thread, "review_annotations", result=last_result(demo, thread), comment=COMMENT
        )
        done = completed(demo, thread)

    _annotated_and_reviewed(demo, thread, "", review, project)
    assert at(done, "workflow") == project.library_reference(ANNOTATION)


def test_modelling_mode_runs_every_step_and_merges_the_proposed_model(
    library_world: ApiWorld, seeded_library: SeededLibrary, tmp_path: Path
) -> None:
    """Every step, the included Workflows' and those that start on request too: the host runs
    the plan, the process assistant and the assessment when each comes due. Annotation mode is
    its first part, nested with its own "Prepare the entry" and run as the library ships it; the
    later steps read its reviewed annotations, the review's comment and the written-out entry
    through what it exports (processes.md P-13)."""
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    index = _index(["Person", "Monastery", "livesIn", "name"])
    fused: JsonValue = [{"ref": PERSON, "score": 0.033}]
    example = demo.reference(EXAMPLE.item_id)
    similar: JsonValue = [{"ref": example, "score": 0.91, "refers_to": "item"}]
    with current_connector(library_world) as connector:
        thread = project.start(MODELLING, "Model Ortwin's entry")
        expand = attach(demo, thread, connector)
        assert at(expand, "step_key") == "annotation.prepare_subject.expand"
        run_shipped_tool(connector, expand, "expand-abbreviations.mjs", tmp_path, held=True)
        mark(demo, connector, demo.next_start(connector), "annotation.annotate", MARKS)
        review = answer(
            demo,
            thread,
            "annotation.review_annotations",
            result=last_result(demo, thread),
            comment=COMMENT,
        )
        candidates = _tool_turn(demo, connector, "find_term_candidates")
        reviewed = _reviewed(demo, thread, review, project)
        given = as_object(at(candidates, "tool", "inputs", "annotations", "value"))
        assert {key: given[key] for key in reviewed} == reviewed, "the reviewed annotations"
        finish_tool(connector, candidates, {"candidates": ("text", CANDIDATES)})
        for step_key, outputs in (
            ("equivalent_terms.embed", {"index": ("derived", index)}),
            ("equivalent_terms.dense", {"ranking": ("item_refs", fused)}),
            ("equivalent_terms.lexical", {"ranking": ("item_refs", fused)}),
            ("equivalent_terms.fuse", {"ranking": ("item_refs", fused)}),
            ("similar_examples.embed", {"index": ("derived", _index(["ortwin"]))}),
            ("similar_examples.dense", {"ranking": ("item_refs", similar)}),
        ):
            finish_tool(connector, _tool_turn(demo, connector, step_key), outputs)
        _agent_answers(demo, connector, thread, "plan", PLAN)
        _propose_example(demo, connector, demo.next_start(connector))
        _agent_answers(demo, connector, thread, "assistant", "Nothing to change in the process.")
        report = check_report(demo, thread)
        _agent_answers(demo, connector, thread, "assess", "The example models the entry.")
        proposed = str(at(step_outputs(demo, thread, "propose")["result"], "change_set_id"))
        merge_in_review(demo, thread, proposed, "The example matches the reviewed entry.")
        done = completed(demo, thread)

    assert _annotated_and_reviewed(demo, thread, "annotation.", review, project) == reviewed
    selected = _selected_slice(demo, thread)
    assert selected in input_text(requested(demo, thread, "turn_requested", "plan")), "plan"
    proposing = input_text(requested(demo, thread, "turn_requested", "propose"))
    for passed in (COMMENT, CANDIDATES, PLAN, selected, *(quote for _, quote, _ in MARKS)):
        assert passed in proposing, f"propose reads {passed!r}"
    view = demo.get(f"/content/change-sets/{proposed}")
    (made,) = each(view, "items")
    assert (at(made, "kind"), at(view, "change_set", "state")) == ("few_shot_example", "merged")
    assert (at(report, "change_set_id"), at(report, "status")) == (proposed, CheckStatus.PASSED)
    assessed = input_text(requested(demo, thread, "turn_requested", "assess"))
    assert proposed in assessed, "the assessment reads the proposed change set"
    assert recorded_kinds(step_outputs(demo, thread, "merge")) == declared_outputs(
        MODELLING, "merge"
    )
    assert at(done, "workflow") == project.library_reference(MODELLING)


def _selected_slice(demo: Demo, thread: str) -> str:
    """The modelling Run's ontology slice, its text, checked against its step: of the kinds
    it declares, only the bound model's terms, and the terms the similar examples name (the
    step's description, content D-19): the ranked example states a person with a name."""
    outputs = step_outputs(demo, thread, "slice")
    assert recorded_kinds(outputs) == declared_outputs(MODELLING, "slice")
    selected = str(at(outputs["slice"], "value"))
    cards = {str(at(card, "iri")) for card in each(outputs["terms"], "value")}
    assert cards <= MODEL_TERMS, "the slice selects terms of the bound model only"
    named = {"Person", "name"}
    assert {f"{FICTIONAL_NAMESPACE}{term}" for term in named} <= cards, "the example's terms"
    for term in named:  # as prefixed names, the model declaring `ex:` (slice/render.py)
        assert f"ex:{term}" in selected, f"the slice's text names ex:{term}"
    return selected


def _propose_example(
    demo: Demo, connector: WebSocketTestSession, start: dict[str, JsonValue]
) -> None:
    """The modelling agent proposes the entry's model as an accepted example for modelling."""
    assert at(start, "step_key") == "propose"
    accept_turn(connector, start)
    content: JsonValue = {**EXAMPLE.content, "name": "Ortwin Fabelmann, reviewed"}
    edits: list[JsonValue] = [{"operation": "create", "content": content}]
    proposed = call(demo, start, "propose_change_set", {"title": "Model Ortwin", "edits": edits})
    assert proposed["outcome"] == "proposed", proposed
    finish_agent(connector, start, "Proposed the entry's model as an example.")


def _agent_answers(
    demo: Demo, connector: WebSocketTestSession, thread: str, step_key: str, text: str
) -> None:
    """The host runs the step that starts on request, and its agent answers with `text`."""
    run_when_due(demo, thread, step_key)
    start = demo.next_start(connector)
    assert at(start, "step_key") == step_key
    accept_turn(connector, start)
    finish_agent(connector, start, text)


def _reviewed(demo: Demo, thread: str, review: int, project: PinnedProject) -> dict[str, JsonValue]:
    """The annotation set the review answer `review` confirmed, as items store it (without its
    output kind): the agent's marks on the entry, against the project's label list."""
    confirmed = as_object(payload_of(demo, thread, review)["result"])
    reviewed = {key: value for key, value in confirmed.items() if key != "output_kind"}
    marks = [(at(mark, "label"), at(mark, "quote")) for mark in each(reviewed, "annotations")]
    versions = (reviewed["document"], reviewed["label_list"])
    expected = [(label, quote) for _, quote, label in MARKS]
    assert (marks, versions) == (expected, (demo.entry, project.own("label_list"))), reviewed
    return reviewed


def _annotated_and_reviewed(
    demo: Demo, thread: str, prefix: str, review: int, project: PinnedProject
) -> dict[str, JsonValue]:
    """What Annotation mode's steps made in a Run, their keys after `prefix` (`annotation.`
    where Modelling mode runs it); the reviewed set. The entry written out, which the annotating
    agent reads; its marks; the reviewed set, proposed to project content as reviewed. Both
    steps are Annotation mode's own, placed there, not copies (`versions_used.placement`)."""
    written = step_outputs(demo, thread, f"{prefix}prepare_subject.expand")
    assert recorded_kinds(written) == declared_outputs(PREPARE, "expand")
    (unit,) = each(written["expanded"], "value")
    assert ABBREVIATION[1] in str(at(unit, "text")), "the abbreviation written out"
    annotate = requested(demo, thread, "turn_requested", f"{prefix}annotate")
    assert str(at(unit, "text")) in input_text(annotate), "annotate reads the written-out entry"
    marked = step_outputs(demo, thread, f"{prefix}annotate")["result"]
    marks = [(at(mark, "label"), at(mark, "quote")) for mark in each(marked, "annotations")]
    assert marks == [(label, quote) for _, quote, label in MARKS], marked
    asked = requested(demo, thread, "human_step_requested", f"{prefix}review_annotations")
    own = project.library_reference(ANNOTATION)
    for request, key in (
        (at(annotate, "versions_used"), "annotate"),
        (asked, "review_annotations"),
    ):
        assert at(request, "placement") == {"workflow": own, "key": key}, "Annotation mode's step"
    reviewed = _reviewed(demo, thread, review, project)
    (annotations,) = proposed_from(demo, thread, review)
    (artifact,) = each(annotations, "items")
    assert (at(artifact, "kind"), at(artifact, "change")) == ("artifact", "added")
    saved = as_object(at(item_made(demo, artifact), "definition", "content"))
    assert saved == reviewed, "the reviewed annotations go to project content as reviewed"
    return reviewed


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
    PREPARE: test_prepare_the_entry_writes_out_its_abbreviations,
    SIMILAR: test_select_similar_examples_ranks_the_accepted_examples,
    EQUIVALENT: test_match_equivalent_terms_fuses_the_dense_and_lexical_rankings,
    COVERAGE: test_check_trigger_coverage_reports_the_triggers_the_corpus_misses,
    GUIDELINE: test_build_the_annotation_guideline_merges_the_rendered_guideline,
    ANNOTATION: test_annotation_mode_proposes_the_reviewed_annotations_to_project_content,
    MODELLING: test_modelling_mode_runs_every_step_and_merges_the_proposed_model,
}
"""Each library Workflow the tests here run, with the test that runs it."""
