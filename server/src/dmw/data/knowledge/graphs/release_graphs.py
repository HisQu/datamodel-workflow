"""The graphs a release carries besides its members' own (K-10, ID-3): what a viewer such as
ResearchSpace needs to show the data in its context. All pure functions of what module B
read at exact versions, so they rebuild byte for byte.

- A **model graph** is one ontology module at one item version, named by that version's
  IRI. Its blank nodes are skolemised into IRIs below it (RDF 1.1 §3.5), so the graph needs
  no blank-node canonicalisation to serialise.
- A **source graph** is one document at one version, named by that version's IRI. It
  carries the full text of the document and of each of its segments with their offsets, so
  a page can show the passage a statement came from (Q-126). Segments reference their
  parents directly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.dmw_terms import (
    DOCUMENT_VERSION,
    END,
    ORDINAL,
    SEGMENT_VERSION,
    SEGMENT_VERSION_TYPE,
    START,
)
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import DCTERMS, RDF_TYPE, SCHEMA, XSD_NON_NEGATIVE_INTEGER
from dmw.kernel.refs import SegmentPath, SegmentRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.kernel.rdf import Term
    from dmw.kernel.refs import VersionRef


@dataclass(frozen=True, slots=True)
class ModelModule:
    """One ontology module version, with its blank nodes already skolemised."""

    reference: VersionRef
    triples: tuple[tuple[Iri, Iri, Term], ...]


@dataclass(frozen=True, slots=True)
class SourceSegment:
    path: str
    """The segment's path in text form (`head/subentry.1`), empty for the document itself."""
    segment_type: str
    ordinal: int | None
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """One document version: its key, full text and every segment, parents first."""

    reference: VersionRef
    key: str
    text: str
    segments: tuple[SourceSegment, ...]


def model_graph_quads(module: ModelModule, iris: KnowledgeIris) -> list[Quad]:
    graph = iris.item_version(module.reference)
    return [Quad(subject, predicate, value, graph) for subject, predicate, value in module.triples]


def source_graph_quads(document: SourceDocument, iris: KnowledgeIris) -> list[Quad]:
    graph = iris.item_version(document.reference)
    quads: list[Quad] = []

    def add(subject: Iri, predicate: Iri, value: Term) -> None:
        quads.append(Quad(subject, predicate, value, graph))

    def positions(subject: Iri, segment: SourceSegment) -> None:
        add(subject, START, Literal(str(segment.start), XSD_NON_NEGATIVE_INTEGER))
        add(subject, END, Literal(str(segment.end), XSD_NON_NEGATIVE_INTEGER))
        add(subject, SCHEMA["text"], Literal(document.text[segment.start : segment.end]))

    add(graph, RDF_TYPE, DOCUMENT_VERSION)
    add(graph, DCTERMS["identifier"], Literal(document.key))
    for segment in document.segments:
        if not segment.path:
            positions(graph, segment)
            continue
        path = SegmentPath.parse(segment.path)
        node = iris.segment(SegmentRef(document=document.reference, segment_path=path))
        parent = (
            iris.segment(
                SegmentRef(
                    document=document.reference,
                    segment_path=SegmentPath(steps=path.steps[:-1]),
                )
            )
            if len(path.steps) > 1
            else graph
        )
        add(node, RDF_TYPE, SEGMENT_VERSION)
        add(node, SEGMENT_VERSION_TYPE, Literal(segment.segment_type))
        if segment.ordinal is not None:
            add(node, ORDINAL, Literal(str(segment.ordinal), XSD_NON_NEGATIVE_INTEGER))
        add(node, DCTERMS["isPartOf"], parent)
        add(parent, DCTERMS["hasPart"], node)
        positions(node, segment)
    return quads


def source_segment_paths(document: SourceDocument, iris: KnowledgeIris) -> dict[str, str]:
    """Each segment node of the document's source graph, by its IRI, with the segment's path:
    how a reader of the graph names the segment the content reference opens (#104)."""
    return {
        iris.segment(
            SegmentRef(document=document.reference, segment_path=SegmentPath.parse(segment.path))
        ).value: segment.path
        for segment in document.segments
        if segment.path
    }


def release_context_quads(
    modules: Sequence[ModelModule], documents: Sequence[SourceDocument], iris: KnowledgeIris
) -> list[Quad]:
    """The model and source graphs of a release, in one list."""
    quads: list[Quad] = []
    for module in modules:
        quads.extend(model_graph_quads(module, iris))
    for document in documents:
        quads.extend(source_graph_quads(document, iris))
    return quads
