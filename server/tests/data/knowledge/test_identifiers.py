"""IRIs (knowledge-data.md K-4, ADR-0012): each is a pure function of an ID or reference,
so it is stable, and the server's parser resolves every form back to what it names."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.api.routes.data.browser_identifiers import prefers_html
from dmw.data import (
    AgentIri,
    CollectionVersionIri,
    CurationDecisionId,
    CurationDecisionIri,
    DatasetId,
    DatasetIri,
    ExtractionIri,
    ItemVersionIri,
    KnowledgeIris,
    LlmRouteIri,
    ProjectIri,
    ResolvedIri,
    TermsIri,
    ThreadIri,
    load_provenance_mapping,
)
from dmw.data.knowledge.graphs.packages import extraction_graphs
from dmw.kernel.dmw_terms import ProvenanceRole
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.rdf import Iri
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, ThreadEntryRef, VersionRef
from tests.data.knowledge import fictional_facts as fictional

BASE: Final = "https://dmw.example.invalid/id"
IRIS: Final = KnowledgeIris(BASE)
SOURCE: Final = ThreadEntryRef.parse(f"{fictional.THREAD}#7")
DATASET: Final = DatasetId.generate()
DECISION: Final = CurationDecisionId.generate()
PROJECT: Final = ProjectId.generate()
THREAD: Final = ThreadId.parse(fictional.THREAD)
TURN: Final = TurnId.generate()
USER: Final = UserId.generate()
CONNECTOR: Final = ConnectorId.generate()
DOCUMENT: Final = VersionRef.parse(fictional.DOCUMENT)
SEGMENT: Final = SegmentRef.parse(f"{fictional.DOCUMENT}#subentry.2/sentence.1")
COLLECTION: Final = CollectionVersionRef.parse(fictional.CONTENT_VERSION)

CASES: Final[list[tuple[Iri, ResolvedIri]]] = [
    (IRIS.project(PROJECT), ProjectIri(PROJECT)),
    (IRIS.extraction(SOURCE), ExtractionIri(SOURCE, "graph", None)),
    (IRIS.provenance_graph(SOURCE), ExtractionIri(SOURCE, "provenance", None)),
    (IRIS.annotation(SOURCE, 2), ExtractionIri(SOURCE, "annotation", 2)),
    (IRIS.target(SOURCE, 2), ExtractionIri(SOURCE, "target", 2)),
    (IRIS.position_selector(SOURCE, 2), ExtractionIri(SOURCE, "position", 2)),
    (IRIS.quote_selector(SOURCE, 2), ExtractionIri(SOURCE, "quote", 2)),
    (IRIS.dataset(DATASET), DatasetIri(DATASET, None)),
    (IRIS.dataset_version(DATASET, 3), DatasetIri(DATASET, 3)),
    (IRIS.curation_decision(DECISION), CurationDecisionIri(DECISION)),
    (IRIS.item_version(DOCUMENT), ItemVersionIri(DOCUMENT, None, None)),
    (IRIS.segment(SEGMENT), ItemVersionIri(DOCUMENT, SEGMENT, None)),
    (IRIS.label(DOCUMENT, "person"), ItemVersionIri(DOCUMENT, None, "person")),
    (IRIS.collection_version(COLLECTION), CollectionVersionIri(COLLECTION)),
    (IRIS.thread(THREAD), ThreadIri(THREAD, None, None)),
    (IRIS.thread_entry(SOURCE), ThreadIri(THREAD, SOURCE, None)),
    (IRIS.turn(THREAD, TURN), ThreadIri(THREAD, None, TURN)),
    (
        IRIS.step_run(SOURCE, "tag.places"),
        ThreadIri(THREAD, None, None, step_run=("tag.places", 7)),
    ),
    (IRIS.answer(SOURCE), ThreadIri(THREAD, None, None, answer=SOURCE)),
    (
        IRIS.llm_route("api_key", "my route", "vendor/model:7b"),
        LlmRouteIri(("api_key", "my route", "vendor/model:7b")),
    ),
    (IRIS.llm_route("agent", "codex", None), LlmRouteIri(("agent", "codex", "default"))),
    (IRIS.user(USER), AgentIri("user", (str(USER),))),
    (IRIS.connector(CONNECTOR), AgentIri("connector", (str(CONNECTOR),))),
    (
        IRIS.software_agent("api_key", "my route", "vendor/model:7b"),
        AgentIri("software_agent", ("api_key", "my route", "vendor/model:7b")),
    ),
    (
        IRIS.association(IRIS.turn(THREAD, TURN), ProvenanceRole.HOST, IRIS.user(USER)),
        ThreadIri(THREAD, None, TURN),
    ),
    (
        IRIS.association(IRIS.curation_decision(DECISION), ProvenanceRole.CURATOR, IRIS.user(USER)),
        CurationDecisionIri(DECISION),
    ),
    (
        IRIS.association(IRIS.answer(SOURCE), ProvenanceRole.REVIEWER, IRIS.user(USER)),
        ThreadIri(THREAD, None, None, answer=SOURCE),
    ),
]


@pytest.mark.parametrize(("iri", "expected"), CASES)
def test_every_issued_iri_resolves_to_what_it_names(iri: Iri, expected: ResolvedIri) -> None:
    assert iri.value.startswith(f"{BASE}/")
    assert IRIS.resolve(iri.value.removeprefix(BASE)) == expected


def test_iris_are_a_pure_function_of_ids_and_references() -> None:
    again = KnowledgeIris(BASE)
    assert [iri for iri, _ in CASES] == [
        again.project(PROJECT),
        again.extraction(SOURCE),
        again.provenance_graph(SOURCE),
        again.annotation(SOURCE, 2),
        again.target(SOURCE, 2),
        again.position_selector(SOURCE, 2),
        again.quote_selector(SOURCE, 2),
        again.dataset(DATASET),
        again.dataset_version(DATASET, 3),
        again.curation_decision(DECISION),
        again.item_version(DOCUMENT),
        again.segment(SEGMENT),
        again.label(DOCUMENT, "person"),
        again.collection_version(COLLECTION),
        again.thread(THREAD),
        again.thread_entry(SOURCE),
        again.turn(THREAD, TURN),
        again.step_run(SOURCE, "tag.places"),
        again.answer(SOURCE),
        again.llm_route("api_key", "my route", "vendor/model:7b"),
        again.llm_route("agent", "codex", None),
        again.user(USER),
        again.connector(CONNECTOR),
        again.software_agent("api_key", "my route", "vendor/model:7b"),
        again.association(again.turn(THREAD, TURN), ProvenanceRole.HOST, again.user(USER)),
        again.association(
            again.curation_decision(DECISION), ProvenanceRole.CURATOR, again.user(USER)
        ),
        again.association(again.answer(SOURCE), ProvenanceRole.REVIEWER, again.user(USER)),
    ]
    curator = IRIS.association(
        IRIS.curation_decision(DECISION), ProvenanceRole.CURATOR, IRIS.user(USER)
    )
    assert curator == IRIS.curation_decision(DECISION).child("associations", "curator", str(USER))
    assert IRIS.at("datasets/x/versions/1").value == f"{BASE}/datasets/x/versions/1"


def test_iris_issued_before_w13_still_resolve() -> None:
    """A person's review and the provisional terms had IRIs of their own before W-13."""
    assert IRIS.resolve("/terms") == TermsIri()
    review = f"/extractions/{fictional.THREAD}/7/review"
    assert IRIS.resolve(review) == ExtractionIri(SOURCE, "review", None)
    assert IRIS.resolve(f"{review}/associations/model/x") == ExtractionIri(SOURCE, "review", None)


def test_every_node_of_the_graphs_is_an_iri_the_server_resolves() -> None:
    mapping = load_provenance_mapping("")
    for facts in (fictional.agent_facts(), fictional.human_facts()):
        graphs = extraction_graphs(facts, mapping, IRIS)
        nodes = {
            term
            for quad in (*graphs.assertion, *graphs.provenance)
            for term in (quad.subject, quad.object, quad.graph)
            if isinstance(term, Iri) and term.value.startswith(f"{BASE}/")
        }
        for node in nodes:
            IRIS.resolve(node.value.removeprefix(BASE).partition("#")[0])


@pytest.mark.parametrize(
    "path",
    ["/nothing/here", "/extractions/not-a-thread/7", "/datasets/x/versions/0", "/threads"],
)
def test_a_path_dmw_never_issues_is_an_invalid_identifier(path: str) -> None:
    with pytest.raises(DmwError) as raised:
        IRIS.resolve(path)
    assert raised.value.code is ErrorCode.INVALID_IDENTIFIER


@pytest.mark.parametrize(
    ("accept", "html"),
    [
        ("text/html,application/xhtml+xml,*/*;q=0.8", True),
        ("text/html;q=0,application/json", False),
        ("application/json,text/html;q=0.5", False),
        ("text/html,application/n-quads;q=0", True),
        ("*/*", False),
    ],
)
def test_html_navigation_is_explicit_and_respects_accept_quality(
    accept: str, *, html: bool
) -> None:
    assert prefers_html(accept) is html
