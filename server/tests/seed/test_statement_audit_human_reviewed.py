"""Spec (orchestrator decision on real-LLM Run 4, 10 Dec 2026): when a human review step
revises or confirms an agent extraction (`prov:wasRevisionOf`, without asserting its PROV-O
super-property `prov:wasDerivedFrom`), the statement audit's queries recover both the
generating step and its LLM (A2-A8, FC) and the human review step (A10), giving the exact
same answers with and without OWL-RL entailment; and `statement_audit_walk` resolves both
`human_review`/`carried_forward` chains and `ontology_terms` selectors without raising. No
server, no database. Fictional data only."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import httpx2
import pyoxigraph
import pytest
import rdflib
import reasonable

from tests.e2e.sandbox_seed import ApiSession
from tests.e2e.statement_audit import QUERIES, Row, answer, as_rows, expected
from tests.e2e.statement_audit_walk import (
    CHECKED,
    REAL_LLM,
    _agent_request_entry,
    _read_versions,
    _reviews,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

ROOT: Final = Path(__file__).resolve().parents[3]
FIXTURE: Final = Path(__file__).resolve().with_name("statement_audit_human_reviewed.nq")
ONTOLOGIES: Final = (
    ROOT / "server/seed/dmw-process-ontology/items/ontology-modules/prov-o.ttl",
    ROOT / "server/seed/dmw-process-ontology/items/ontology-modules/p-plan.ttl",
    ROOT / "server/src/dmw/content/process/graph/dmw-process.ttl",
    ROOT / "server/src/dmw/kernel/dmw-terms.ttl",
)

BASE: Final = "http://example.invalid/id"
RESULT: Final = f"{BASE}/extractions/t1/21"
REVIEWED: Final = f"{BASE}/extractions/t1/17"
CONTENT_VERSION: Final = f"{BASE}/collections/c1/versions/v1"
VALUES: Final = {
    "base": BASE,
    "result": RESULT,
    "run": f"{BASE}/threads/t1",
    "step_run": f"{BASE}/threads/t1/steps/extract/runs/6",
    "workflow": f"{BASE}/items/wf-extract/versions/v1",
    "definition": f"{BASE}/items/step-extract/versions/v1",
    "prompt": f"{BASE}/items/prompt-extract/versions/v1",
    "read": f"{BASE}/items/guideline/versions/v1 {BASE}/items/ont-core/versions/v1",
    "ada": f"{BASE}/users/ada",
    f"{BASE}/items/wf-extract/versions/v1": f"{BASE}/change-sets/cs1",
    f"{BASE}/items/step-extract/versions/v1": f"{BASE}/change-sets/cs1",
    f"{BASE}/items/prompt-extract/versions/v1": f"{BASE}/change-sets/cs1",
    f"{BASE}/items/guideline/versions/v1": f"{BASE}/change-sets/cs1",
    f"{BASE}/items/ont-core/versions/v1": f"{BASE}/change-sets/cs1",
}
NAMES: Final = sorted(path.stem for path in QUERIES.glob("*.rq"))


def _plain_store() -> pyoxigraph.Store:
    store = pyoxigraph.Store()
    store.bulk_load(FIXTURE.read_bytes(), pyoxigraph.RdfFormat.N_QUADS)
    return store


def _entailed_store() -> pyoxigraph.Store:
    store = _plain_store()
    union = rdflib.Graph()
    for path in ONTOLOGIES:
        union.parse(path, format="turtle")
    ntriples = "\n".join(f"{quad.subject} {quad.predicate} {quad.object} ." for quad in store)
    union.parse(data=ntriples, format="nt")
    reasoner = reasonable.PyReasoner()
    reasoner.from_graph(union)
    entailed = rdflib.Graph()
    for subject, predicate, obj in reasoner.reason():
        if isinstance(subject, (rdflib.URIRef, rdflib.BNode)) and isinstance(
            predicate, rdflib.URIRef
        ):
            entailed.add((subject, predicate, obj))
    store.bulk_load(
        entailed.serialize(format="nt").encode("utf-8"),
        pyoxigraph.RdfFormat.N_TRIPLES,
        to_graph=pyoxigraph.NamedNode("urn:dmw-audit:entailed"),
    )
    return store


@pytest.fixture(scope="module")
def plain() -> pyoxigraph.Store:
    return _plain_store()


@pytest.fixture(scope="module")
def entailed() -> pyoxigraph.Store:
    return _entailed_store()


def _expected_for(name: str) -> set[Row]:
    if name == "a7-reviews":
        return _reviews(VALUES)
    if name in CHECKED:
        return expected(name, VALUES, REAL_LLM)
    by_name: dict[str, list[dict[str, str]]] = {
        "a1-passage": [
            {
                "object": '"Gerlach Nirgendwer"',
                "predicate": "http://example.invalid/petitions#hasName",
                "quote": '"Gerlach Nirgendwer"',
                "result": RESULT,
                "segment": f"{BASE}/items/doc-1/versions/v1/segments/head",
                "statement": f"{RESULT}/statements/1",
                "subject": f"{REVIEWED}/entities/gerlach",
            },
            {
                "object": "http://example.invalid/petitions#Person",
                "predicate": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                "quote": '"Gerlach Nirgendwer"',
                "result": RESULT,
                "segment": f"{BASE}/items/doc-1/versions/v1/segments/head",
                "statement": f"{RESULT}/statements/1",
                "subject": f"{REVIEWED}/entities/gerlach",
            },
        ],
        "a5-role-inputs": [
            {
                "input": f"{VALUES['step_run']}/inputs/guideline",
                "result": RESULT,
                "stepRun": VALUES["step_run"],
                "version": f"{BASE}/items/guideline/versions/v1",
            },
            {
                "input": f"{VALUES['step_run']}/inputs/terms",
                "result": RESULT,
                "stepRun": VALUES["step_run"],
                "version": f"{BASE}/items/ont-core/versions/v1",
            },
        ],
        "a6-llm": [
            {
                "agent": '"@agentclientprotocol/codex-acp"',
                "agentVersion": '"2.12.0"',
                "ran": '"gpt-6.1-sol"',
                "requested": '"gpt-6.1-sol"',
                "result": RESULT,
                "route": f"{BASE}/routes/agent/codex/gpt-6.1-sol",
            }
        ],
        "a8-unreviewed": [
            {"result": RESULT, "source": f"{BASE}/items/c1/versions/v1"},
            {"result": RESULT, "source": f"{BASE}/items/corpus-1/versions/v1"},
            {"result": RESULT, "source": f"{BASE}/items/doc-1/versions/v1"},
        ],
        "a10-human-review": [
            {
                "pinned": f"{BASE}/items/step-review/versions/v1",
                "ran": f"{BASE}/items/step-review/versions/v1",
                "result": RESULT,
                "reviewed": REVIEWED,
                "reviewedAfterRunStart": '"true"^^xsd:boolean',
                "reviewer": VALUES["ada"],
                "step": f"{VALUES['workflow']}/steps/review_extraction",
                "stepRun": f"{VALUES['run']}/steps/review_extraction/runs/20",
                "workflow": VALUES["workflow"],
            }
        ],
        "fb-approvals": [],
    }
    return as_rows(by_name[name])


# Spec: orchestrator decision (10 Dec 2026) -> on a human-reviewed result linked by
# prov:wasRevisionOf alone, every audit query matches its expected rows (generating step, LLM,
# ontology-module review coverage and human review step) identically with and without OWL-RL.
@pytest.mark.parametrize("name", NAMES)
def test_human_reviewed_result_answers_match_with_and_without_reasoner(
    plain: pyoxigraph.Store, entailed: pyoxigraph.Store, name: str
) -> None:
    without_reasoner = as_rows(
        answer(plain, name, content_version=CONTENT_VERSION, results=(RESULT,))
    )
    with_reasoner = as_rows(
        answer(entailed, name, content_version=CONTENT_VERSION, results=(RESULT,))
    )
    assert without_reasoner == _expected_for(name)
    assert with_reasoner == without_reasoner


# Spec: statement_audit_walk after-step (Run 3/4 finding & Piece A item 3) -> follows
# human_review and carried_forward chains to the generating agent turn's request_entry, and
# includes ontology_terms selectors' domain modules alongside item selectors.
def test_after_walk_resolves_revision_chains_and_ontology_terms_selectors() -> None:
    responses: dict[str, object] = {
        "/api/knowledge-data/extractions/t1/21": {
            "source": "t1#21",
            "facts": {"generation": {"kind": "human_review", "reviewed_output": "t1#17"}},
        },
        "/api/knowledge-data/extractions/t1/17": {
            "source": "t1#17",
            "facts": {"generation": {"kind": "agent_turn", "request_entry": 6}},
        },
        "/api/projects/p1/content/items/by-id/guide-1": {"reference": "guide-1@v1"},
        "/api/projects/p1/content/ontology/terms": {
            "modules": [
                {
                    "graph": "model",
                    "item_id": "ont-1",
                    "library": None,
                    "reference": "ont-1@v1",
                },
                {
                    "graph": "model",
                    "item_id": "lib-ont",
                    "library": {"project_id": "lib-1", "version": "lib-1@v1"},
                    "reference": "lib-ont@v1",
                },
                {
                    "graph": "process",
                    "item_id": "dmw-proc",
                    "library": None,
                    "reference": "dmw-proc@v1",
                },
            ]
        },
    }

    def handler(request: httpx2.Request) -> httpx2.Response:
        body = responses.get(request.url.path)
        if body is None:
            return httpx2.Response(404)
        return httpx2.Response(200, json=body)

    carried_forward: JsonValue = {
        "source": "t2#3",
        "facts": {"generation": {"kind": "carried_forward", "revises": "t1#21"}},
    }
    step: JsonValue = {
        "placeholders": {
            "guideline": {"selector": {"kind": "item", "item": {"item": "guide-1"}}},
            "terms": {"selector": {"kind": "ontology_terms", "modules": []}},
        }
    }
    with httpx2.Client(
        base_url="http://example.invalid", transport=httpx2.MockTransport(handler)
    ) as client:
        session = ApiSession(client=client, headers={})
        assert _agent_request_entry(session, carried_forward) == ("t1", 6)
        assert _read_versions(session, "p1", BASE, step) == [
            f"{BASE}/items/guide-1/versions/v1",
            f"{BASE}/items/ont-1/versions/v1",
        ]


# Spec (orchestrator Piece 1, 10 Dec 2026): when a step pins `dmwp:usesAgentInstructions`, A4
# reports it as pinned (never as an unpinned prompt), A7 reports its merge coverage, and FA
# returns 0 rows on a matching run and catches a forged version, with and without OWL 2 RL.
def test_agent_instructions_pin_covered_by_a4_a7_and_fa_with_and_without_reasoner() -> None:
    dmwp = "https://w3id.org/hisqu/dmw/process#"
    dmwt = "https://w3id.org/hisqu/dmw/terms#"
    rdf_type = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
    prov_used = "http://www.w3.org/ns/prov#used"
    instr_item = f"{BASE}/items/prompt-instr"
    instr_v1, instr_v2 = f"{instr_item}/versions/v1", f"{instr_item}/versions/v2"
    step_def, step_run = VALUES["definition"], VALUES["step_run"]
    cs1 = f"{BASE}/change-sets/cs1"
    merge_g, run_g, proj = f"{cs1}/provenance", f"{VALUES['run']}/provenance", f"{BASE}/projects/p1"
    extra = "\n".join(
        [
            f"<{step_def}> <{dmwp}usesAgentInstructions> <{instr_v1}> <{CONTENT_VERSION}> .",
            f"<{instr_v1}> <{rdf_type}> <{dmwp}Prompt> <{CONTENT_VERSION}> .",
            f"<{instr_v1}> <{dmwp}versionOf> <{instr_item}> <{CONTENT_VERSION}> .",
            f'<{instr_v1}> <{dmwp}contentDigest> "sha256:instr1" <{CONTENT_VERSION}> .',
            f"<{instr_item}> <{dmwp}inModule> <{proj}> <{CONTENT_VERSION}> .",
            f"<{cs1}/merge> <{dmwt}coversVersion> <{instr_v1}> <{merge_g}> .",
            f"<{step_run}> <{prov_used}> <{instr_v1}> <{run_g}> .",
        ]
    )
    plain_store = _plain_store()
    plain_store.bulk_load(extra.encode("utf-8"), pyoxigraph.RdfFormat.N_QUADS)
    entailed_store = _plain_store()
    entailed_store.bulk_load(extra.encode("utf-8"), pyoxigraph.RdfFormat.N_QUADS)
    union = rdflib.Graph()
    for path in ONTOLOGIES:
        union.parse(path, format="turtle")
    ntriples = "\n".join(f"{q.subject} {q.predicate} {q.object} ." for q in entailed_store)
    union.parse(data=ntriples, format="nt")
    reasoner = reasonable.PyReasoner()
    reasoner.from_graph(union)
    entailed_graph = rdflib.Graph()
    for subject, predicate, obj in reasoner.reason():
        if isinstance(subject, (rdflib.URIRef, rdflib.BNode)) and isinstance(
            predicate, rdflib.URIRef
        ):
            entailed_graph.add((subject, predicate, obj))
    entailed_store.bulk_load(
        entailed_graph.serialize(format="nt").encode("utf-8"),
        pyoxigraph.RdfFormat.N_TRIPLES,
        to_graph=pyoxigraph.NamedNode("urn:dmw-audit:entailed"),
    )
    expected_a4 = _expected_for("a4-pins") | {
        tuple(
            sorted(
                {
                    "kind": '"agent instructions"',
                    "pinned": instr_v1,
                    "recorded": instr_v1,
                    "result": RESULT,
                    "stepRun": step_run,
                }.items()
            )
        )
    }
    expected_a7 = _expected_for("a7-reviews") | {
        tuple(
            sorted(
                {
                    "changeSet": cs1,
                    "coverage": '"merge"',
                    "coveredBeforeRun": '"true"^^xsd:boolean',
                    "coveredBy": VALUES["ada"],
                    "mergedBy": VALUES["ada"],
                    "result": RESULT,
                    "version": instr_v1,
                }.items()
            )
        )
    }
    for store in (plain_store, entailed_store):
        assert as_rows(answer(store, "a4-pins", results=(RESULT,))) == expected_a4
        assert as_rows(answer(store, "a7-reviews", content_version=CONTENT_VERSION)) == expected_a7
        assert answer(store, "fa-pin-mismatch") == []

    forged = _plain_store()
    forged_quads = (
        extra.replace(
            f"<{step_run}> <{prov_used}> <{instr_v1}>",
            f"<{step_run}> <{prov_used}> <{instr_v2}>",
        )
        + f"\n<{instr_v2}> <{dmwp}versionOf> <{instr_item}> <{CONTENT_VERSION}> .\n"
    )
    forged.bulk_load(forged_quads.encode("utf-8"), pyoxigraph.RdfFormat.N_QUADS)
    assert answer(forged, "fa-pin-mismatch") == [
        {
            "kind": '"agent instructions"',
            "pinned": instr_v1,
            "recorded": instr_v2,
            "stepRun": step_run,
        }
    ]
