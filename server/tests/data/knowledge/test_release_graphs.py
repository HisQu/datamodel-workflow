"""The model and source graphs of a release (knowledge-data.md K-10) and the by-value
comparison the export guard relies on. Pure; fictional documents and a fictional module."""

from __future__ import annotations

from typing import Final

from dmw.data import ItemVersionIri, KnowledgeIris, ModelModule, SourceDocument, SourceSegment
from dmw.data.knowledge.graphs.comparison import comparison_digest
from dmw.data.knowledge.graphs.release_graphs import release_context_quads
from dmw.kernel.ids import ItemId
from dmw.kernel.rdf import Iri, Literal, canonical_n_quads
from dmw.kernel.rdf_vocabularies import DCTERMS, RDF_TYPE, SCHEMA
from dmw.kernel.refs import SegmentRef, VersionRef

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
EX: Final = "http://example.invalid/fictional#"
DOCUMENT: Final = VersionRef.parse(f"{ItemId.generate()}@{'a' * 40}")
MODULE: Final = VersionRef.parse(f"{ItemId.generate()}@{'b' * 40}")
TEXT: Final = "Ortwin Fabelmann, cleric.\n1. Asks for a benefice in Sonstwo; granted."
SOURCE: Final = SourceDocument(
    reference=DOCUMENT,
    key="1/1",
    text=TEXT,
    segments=(
        SourceSegment(path="", segment_type="entry", ordinal=None, start=0, end=len(TEXT)),
        SourceSegment(path="head", segment_type="head", ordinal=None, start=0, end=25),
        SourceSegment(path="subentry.1", segment_type="subentry", ordinal=1, start=26, end=67),
        SourceSegment(
            path="subentry.1/sentence.2", segment_type="sentence", ordinal=2, start=45, end=67
        ),
    ),
)
MODEL: Final = ModelModule(
    reference=MODULE,
    triples=(
        (Iri(f"{EX}Person"), RDF_TYPE, Iri("http://www.w3.org/2002/07/owl#Class")),
        (
            Iri(f"{EX}Person"),
            Iri("http://www.w3.org/2000/01/rdf-schema#subClassOf"),
            IRIS.blank_node(MODULE, "b1o1"),
        ),
        (
            Iri(f"{EX}Person"),
            Iri("http://www.w3.org/2000/01/rdf-schema#label"),
            Literal("Person", None, "en"),
        ),
    ),
)


def test_the_model_graph_is_the_module_under_its_item_version_with_skolemised_blank_nodes() -> None:
    quads = release_context_quads([MODEL], [], IRIS)
    graph = IRIS.item_version(MODULE)

    assert {quad.graph for quad in quads} == {graph}
    assert any(quad.object == IRIS.blank_node(MODULE, "b1o1") for quad in quads)
    skolem = IRIS.blank_node(MODULE, "b1o1").value.removeprefix(IRIS.base.value)
    assert isinstance(IRIS.resolve(skolem), ItemVersionIri)


def test_the_source_graph_carries_the_full_text_and_every_part_below_its_parent() -> None:
    quads = release_context_quads([], [SOURCE], IRIS)
    graph = IRIS.item_version(DOCUMENT)
    texts = {quad.subject: quad.object for quad in quads if quad.predicate == SCHEMA["text"]}
    sentence = IRIS.segment(SegmentRef.parse(f"{DOCUMENT}#subentry.1/sentence.2"))
    subentry = IRIS.segment(SegmentRef.parse(f"{DOCUMENT}#subentry.1"))

    assert {quad.graph for quad in quads} == {graph}
    assert texts[graph] == Literal(TEXT)
    assert texts[subentry] == Literal(TEXT[26:67])
    assert texts[sentence] == Literal(TEXT[45:67])
    assert any(
        q.subject == sentence and q.predicate == DCTERMS["isPartOf"] and q.object == subentry
        for q in quads
    )
    assert any(
        q.subject == graph and q.predicate == DCTERMS["hasPart"] and q.object == subentry
        for q in quads
    )


def test_the_context_graphs_rebuild_to_the_same_bytes() -> None:
    first = release_context_quads([MODEL], [SOURCE], IRIS)
    again = release_context_quads([MODEL], [SOURCE], IRIS)

    assert canonical_n_quads(first) == canonical_n_quads(again)


def test_a_graph_compares_by_value_not_by_the_lexical_form_a_target_stores() -> None:
    xsd = "http://www.w3.org/2001/XMLSchema#"
    sent = (
        f'<http://x/s> <http://x/p> "7"^^<{xsd}nonNegativeInteger> .\n'
        f'<http://x/s> <http://x/t> "2026-10-21T09:30:15.120Z"^^<{xsd}dateTime> .\n'
    ).encode()
    stored = (
        f'<http://x/s> <http://x/t> "2026-10-21T09:30:15.12Z"^^<{xsd}dateTime> .\n'
        f'<http://x/s> <http://x/p> "7"^^<{xsd}integer> .\n'
    ).encode()
    edited = stored.replace(b'"7"', b'"8"')

    assert comparison_digest(sent) == comparison_digest(stored)
    assert comparison_digest(sent) != comparison_digest(edited)
    assert comparison_digest(b"not n-triples") != comparison_digest(sent)
