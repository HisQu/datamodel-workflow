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

from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.json_forms.rfc8785 import jcs_digest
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
    LIBRARY_ITEMS,
    current_connector,
    declared_outputs,
    pinned_project,
)
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.seed.seed_files import run_seed_tool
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
RUNS: Final = {PREPARE, SIMILAR, EQUIVALENT, COVERAGE}
"""The library Workflows the tests below run, one each."""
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
        sent = as_object(at(start, "tool", "inputs"))
        request = {"inputs": {name: at(value, "value") for name, value in sent.items()}}
        written = run_seed_tool("expand-abbreviations.mjs", request, tmp_path, LIBRARY_ITEMS)
        finish_tool(connector, start, {"expanded": ("text_units", written["expanded"])})
        done = completed(demo, thread)

    read = inputs_read(requested(demo, thread, "tool_turn_requested", "expand"))
    assert read == {"table": [project.own("abbreviation_table")], "units": [demo.entry]}
    outputs = step_outputs(demo, thread, "expand")
    assert _kinds(outputs) == declared_outputs(PREPARE, "expand")
    assert at(outputs["expanded"], "value") == written["expanded"]
    (unit,) = each(outputs["expanded"], "value")
    original = str(at(sent, "units", "value", 0, "text"))
    mapped = [
        (text_at(original, span, "original_"), text_at(str(at(unit, "text")), span, ""))
        for span in each(unit, "source_map")
    ]
    assert ABBREVIATION in mapped, "written out, with a map back to the original text"
    assert at(done, "workflow") == project.library_reference(PREPARE)


def test_select_similar_examples_ranks_the_accepted_examples(
    library_world: ApiWorld, seeded_library: SeededLibrary
) -> None:
    project = pinned_project(library_world, seeded_library.library_project_id)
    demo = project.demo
    example = project.demo.reference(EXAMPLE.item_id)
    with current_connector(library_world) as connector:
        thread = project.start(SIMILAR, "Select similar examples")
        go_live(demo, thread)
        embed = _tool_turn(demo, connector, "embed")
        assert at(embed, "tool", "inputs", "units", "value", "unit_count") == 1, "the example"
        index = _index(["ortwin"])
        finish_tool(connector, embed, {"index": ("derived", index)})
        dense = _tool_turn(demo, connector, "dense")
        assert at(dense, "tool", "inputs", "index", "value") == index
        ranking: JsonValue = [{"ref": example, "score": 0.91, "refers_to": "item"}]
        finish_tool(connector, dense, {"ranking": ("item_refs", ranking)})
        done = completed(demo, thread)

    assert inputs_read(requested(demo, thread, "tool_turn_requested", "embed")) == {
        "units": [example]
    }
    for step_key, made in (("embed", index), ("dense", ranking)):
        outputs = step_outputs(demo, thread, step_key)
        assert _kinds(outputs) == declared_outputs(SIMILAR, step_key)
        assert [at(output, "value") for output in outputs.values()] == [made]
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
    assert terms == 4, "the fictional model's classes and properties"
    for step_key, made in (
        ("embed", index),
        ("dense", dense_ranking),
        ("lexical", lexical_ranking),
        ("fuse", fused),
    ):
        outputs = step_outputs(demo, thread, step_key)
        assert _kinds(outputs) == declared_outputs(EQUIVALENT, step_key)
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
    assert _kinds(outputs) == declared_outputs(COVERAGE, "coverage")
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
    return {"kind": "embedding-index/1", "digest": jcs_digest(manifest), "manifest": manifest}


def _kinds(outputs: dict[str, dict[str, JsonValue]]) -> dict[str, str]:
    """Each recorded output's kind, by its name."""
    return {name: str(at(output, "value_kind")) for name, output in outputs.items()}
