"""Spec (the orchestrator's message of 10 Dec 2026, after finding R6 of package
reuse-example): the statement audit's queries (docs/evaluation/statement-audit/queries) read
no meaning out of an IRI string; the ones that need only the process ontology's core terms,
PROV-O and P-Plan give their complete expected answers on a graph DMW never wrote, the reuse
example's mapping of a fictional team's own records, and find its broken run; every other query
says that it needs DMW's own records. No server, no database. Fictional data only."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest
import rdflib

from tests.e2e.statement_audit import (
    EXPECTED,
    QUERIES,
    answer,
    as_rows,
    expected,
    portable,
    query_text,
)

if TYPE_CHECKING:
    from types import ModuleType

    from rdflib import Graph

EXAMPLE: Final = Path(__file__).resolve().parents[3] / "docs" / "evaluation" / "reuse-example"
PROCESS_ONTOLOGY: Final = (
    Path(__file__).resolve().parents[2] / "src/dmw/content/process/graph/dmw-process.ttl"
)
DMWP: Final = rdflib.Namespace("https://w3id.org/hisqu/dmw/process#")
NON_STEP_PINS: Final = frozenset({"builtWith"})
"""Sub-properties of `dmwp:pins` that record how an artifact was built rather than what a step
or definition pins to execute."""
ON_THE_EXAMPLE: Final = EXPECTED / "reuse-example"
LAB: Final = "https://harbour-lab.example.org/"
RESULTS: Final = tuple(f"{LAB}files/out/run-000{n}/arrivals.jsonl" for n in "78")
"""The team's two results, its pipeline runs' last outputs (records/runs.jsonl)."""
NAMES: Final = sorted(path.stem for path in QUERIES.glob("*.rq"))
PORTABLE: Final = ("a2-step-run", "a3-definition", "a4-pins", "a5-role-inputs", "fa-pin-mismatch")
"""What the paper may call portable: the step runs behind a result, the definition run and
pinned, the pins and what was recorded using, the inputs read, and failure case (a)."""
READS_AN_IRI: Final = re.compile(
    r"\b(STR|STRBEFORE|STRAFTER|STRSTARTS|STRENDS|SUBSTR|REGEX|REPLACE|CONTAINS|ENCODE_FOR_URI)"
    r"\s*\(",
    re.IGNORECASE,
)
"""SPARQL's string functions: no audit query uses one, on an IRI or otherwise."""
TOKENS: Final = re.compile(
    r'(?P<string>"""(?:[^"\\]|\\.|"(?!""))*"""|\'\'\'(?:[^\'\\]|\\.|\'(?!\'\'))*\'\'\''
    r'|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\')'
    r"|(?P<iri><[^<>\"{}|^`\\\s]*>)"
    r"|(?P<comment>#[^\n]*)"
)
"""A query's strings, IRI references and comments, so a comment can be dropped wherever it
stands and a "#" inside an IRI or a string is kept."""


def _mapping() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "reuse_example_mapping", EXAMPLE / "map_records.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MAPPING: Final = _mapping()


def _store(graph: Graph) -> pyoxigraph.Store:
    store = pyoxigraph.Store()
    store.load(graph.serialize(format="nt").encode(), pyoxigraph.RdfFormat.N_TRIPLES)
    return store


@pytest.fixture(scope="module")
def harbour() -> pyoxigraph.Store:
    return _store(MAPPING.map_records(MAPPING.read_records(EXAMPLE / "records")))


def _uncommented(text: str) -> str:
    """`text` without its comments: one may stand between a function's name and its
    parenthesis."""
    return TOKENS.sub(lambda match: " " if match["comment"] is not None else match[0], text)


def _body(name: str) -> str:
    return _uncommented(query_text(name))


def test_a_comment_hides_no_string_function() -> None:
    hidden = 'SELECT * WHERE { ?s ?p ?o FILTER (STRBEFORE # a comment\n (STR(?o), "/v/") = "") }'
    assert READS_AN_IRI.search(_uncommented(hidden)) is not None
    assert _uncommented('<urn:a#b> "# kept" # dropped') == '<urn:a#b> "# kept"  '


@pytest.mark.parametrize("name", NAMES)
def test_no_audit_query_reads_meaning_out_of_an_iri(name: str) -> None:
    assert READS_AN_IRI.search(_body(name)) is None


def test_the_portable_queries_are_the_ones_the_method_note_names() -> None:
    assert tuple(name for name in NAMES if portable(name)) == PORTABLE


@pytest.mark.parametrize("name", NAMES)
def test_a_query_is_portable_or_says_it_needs_dmws_records(name: str) -> None:
    if portable(name):
        assert "dmwt:" not in _body(name)
    else:
        assert "# DMW records:" in query_text(name)


@pytest.mark.parametrize("name", PORTABLE)
def test_a_portable_query_answers_completely_on_the_reuse_example(
    harbour: pyoxigraph.Store, name: str
) -> None:
    rows = answer(harbour, name, results=RESULTS)
    assert as_rows(rows) == expected(name, {"lab": LAB}, ON_THE_EXAMPLE)


def test_failure_case_a_finds_the_reuse_examples_broken_run() -> None:
    """The broken copy's run-0008 recorded the definition and prompt of pipeline version 3,
    although version 4 pins others (the example's README)."""
    records = MAPPING.read_records(EXAMPLE / "records")
    broken = _store(MAPPING.broken_copy(records, platform_defaults=True))
    rows = answer(broken, "fa-pin-mismatch")
    assert as_rows(rows) == expected("fa-pin-mismatch-broken", {"lab": LAB}, ON_THE_EXAMPLE)


# Spec (orchestrator Piece 1, 10 Dec 2026): every sub-property of `dmwp:pins` declared in
# `dmw-process.ttl` for a Workflow step or step definition must be followed by A4, A7 and FA so
# new pin predicates (like `dmwp:usesAgentInstructions`) cannot drift out of the audit queries.
def test_audit_queries_follow_every_step_and_definition_subproperty_of_pins() -> None:
    ontology = rdflib.Graph()
    ontology.parse(PROCESS_ONTOLOGY, format="turtle")
    subproperties: set[rdflib.URIRef] = set()
    frontier: set[rdflib.URIRef] = {DMWP.pins}
    while frontier:
        next_frontier: set[rdflib.URIRef] = set()
        for prop in frontier:
            for subject in ontology.subjects(rdflib.RDFS.subPropertyOf, prop):
                if isinstance(subject, rdflib.URIRef) and subject not in subproperties:
                    subproperties.add(subject)
                    next_frontier.add(subject)
        frontier = next_frontier
    names = {str(prop).removeprefix(str(DMWP)) for prop in subproperties}
    assert "usesAgentInstructions" in names
    step_pins = names - NON_STEP_PINS
    bodies = {query: _body(query) for query in ("a4-pins", "a7-reviews", "fa-pin-mismatch")}
    missing: dict[str, list[str]] = {}
    for query, body in bodies.items():
        # A7 starts from dmwp:ranDefinition (A3 and FA check dmwp:usesDefinition against it).
        required = step_pins - ({"usesDefinition"} if query == "a7-reviews" else set())
        absent = sorted(
            pin for pin in required if not re.search(rf"\bdmwp:{re.escape(pin)}\b", body)
        )
        if absent:
            missing[query] = absent
    assert missing == {}, f"dmwp:pins sub-properties not followed by audit queries: {missing}"
