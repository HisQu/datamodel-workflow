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

from dmw.kernel.json_forms import jcs_text
from tests.api.library_extraction import finish_tool
from tests.e2e.acceptance_demo import (
    as_object,
    attach,
    completed,
    go_live,
    inputs_read,
    requested,
    step_outputs,
    text_at,
)
from tests.e2e.library_project import (
    ABBREVIATION,
    EXAMPLE,
    current_connector,
    declared_outputs,
    pinned_project,
    recorded_kinds,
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

PREPARE: Final = "01a15806-d722-75c5-a78e-28bfc594d292"
SIMILAR: Final = "01a159eb-e1b1-76d3-b59a-d054324eba18"
EQUIVALENT: Final = "01a15be9-5843-739a-a993-1f42b251e033"
COVERAGE: Final = "01a15bda-5b8a-72f2-92e0-c51d3b1382e0"
PERSON: Final = f"{FICTIONAL_NAMESPACE}Person"
MONASTERY: Final = f"{FICTIONAL_NAMESPACE}Monastery"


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
}
"""Each library Workflow the tests here run, with the test that runs it."""
