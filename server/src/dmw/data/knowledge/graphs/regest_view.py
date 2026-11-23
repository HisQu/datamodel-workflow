"""A read-only regest projection of a self-contained ABox and its exact TBox (IM-DOCUMENTS)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.project import (
    SKOS_NAMESPACE,
    BlankNode,
    ModelGraph,
    OxigraphRdfSyntax,
    RdfIri,
    RdfLiteral,
    RdfTriple,
    canonical_graph,
    n_triples_line,
)
from dmw.data.knowledge.graphs.regest_anchors import GraphIndex, anchors_for, sources_in
from dmw.data.knowledge.graphs.regest_values import (
    GraphStatement,
    RegestNode,
    RegestRelation,
    RegestSource,
    RegestView,
)
from dmw.kernel.rdf_vocabularies import DCTERMS, RDF, RDF_TYPE, RDFS

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.public.process import AboxView
    from dmw.content.public.project import CanonicalGraph
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris


def project_regest_turtle(
    abox: bytes, tbox: bytes, profile: AboxView, language: str, *, maximum_triples: int
) -> RegestView:
    """Few-shot TTL adapter; reuse B's parser/canonical encoder and the caller's RDF limit."""
    syntax = OxigraphRdfSyntax()
    graphs = [
        canonical_graph(syntax.parse_turtle(text, maximum_triples=maximum_triples).triples, syntax)
        for text in (abox, tbox)
    ]
    return project_regest(graphs[0], ModelGraph((), graphs[1].triples, {}), profile, language)


def _label(index: GraphIndex, key: str, language: str) -> str | None:
    labels = [
        v
        for p in (RDFS["label"], RdfIri(SKOS_NAMESPACE + "prefLabel"))
        for v in index.objects(key, p)
        if isinstance(v, RdfLiteral)
    ]
    if not labels:
        return None
    return min(
        labels,
        key=lambda v: (
            v.language != language,
            v.language is not None,
            v.language or "",
            v.lexical_form,
        ),
    ).lexical_form


def project_regest(
    abox: CanonicalGraph, tbox: ModelGraph, profile: AboxView, language: str
) -> RegestView:
    """Derive render input without corpus, extraction-record or term-card reads."""
    index = GraphIndex(abox.triples)
    wording = GraphIndex(tbox.triples)
    sources = sources_in(index)
    labels = tuple(
        (key, label)
        for key in sorted(wording.rows.keys() | index.rows.keys())
        if (label := _label(wording, key, language) or _label(index, key, language)) is not None
    )
    names = dict(labels)
    parts = _members_by_wrapper(index)
    nodes: list[RegestNode] = []
    for key in sorted(index.rows):
        classes = tuple(v.value for v in index.objects(key, RDF_TYPE) if isinstance(v, RdfIri))
        roles = profile.classify(classes, tbox)
        if not roles:
            continue
        nodes.append(
            RegestNode(
                key,
                roles,
                classes,
                _label(index, key, language)
                or next((names[c] for c in classes if c in names), None),
                anchors_for(index, key, sources),
                tuple(t for m in parts.get(key, ()) if (t := _member(index, m)) is not None),
            )
        )
    triples = tuple(abox.sorted_triples())
    relations = tuple(
        RegestRelation(
            index.key(t.subject),
            t.predicate.value,
            index.key(t.object),
            names.get(t.predicate.value),
        )
        for t in triples
        if isinstance(t.object, RdfIri | BlankNode)
    )
    return RegestView(tuple(sources.values()), tuple(nodes), relations, triples, labels)


def recorded_statements(
    abox: CanonicalGraph, iris: KnowledgeIris, result: ResultReference, numbers: Iterable[int]
) -> tuple[GraphStatement, ...]:
    """A result's statements as its graph holds them (IM-DOCUMENTS: "purely on the ttl"), keyed
    and ordered by the writer's `KnowledgeIris`; one without members here is left out."""
    index = GraphIndex(abox.triples)
    sources = sources_in(index)
    parts = _members_by_wrapper(index)
    statements: list[GraphStatement] = []
    for number in numbers:
        key = iris.statement(result, number).value
        found = set(parts.get(key, ()))
        ordered = [
            member
            for position in range(1, len(found) + 1)
            if (member := iris.statement_triple(result, number, position).value) in found
        ]
        members = [
            n_triples_line(t)
            for m in [*ordered, *sorted(found - set(ordered))]
            if (t := _member(index, m)) is not None
        ]
        if not members:
            continue
        note = index.one(key, RDFS["comment"])
        words = note.lexical_form if isinstance(note, RdfLiteral) else ""
        anchors = anchors_for(index, key, sources)
        statements.append(GraphStatement(number, key, words, tuple(members), anchors))
    return tuple(statements)


def regest_sources(abox: CanonicalGraph) -> tuple[RegestSource, ...]:
    """The source texts and parts a graph carries, for a regest's text."""
    return tuple(sources_in(GraphIndex(abox.triples)).values())


def _members_by_wrapper(index: GraphIndex) -> dict[str, list[str]]:
    parts: dict[str, list[str]] = {}
    for member in sorted(index.rows):
        for wrapper in index.objects(member, DCTERMS["isPartOf"]):
            parts.setdefault(index.key(wrapper), []).append(member)
    return parts


def _member(index: GraphIndex, member: str) -> RdfTriple | None:
    subject, predicate, value = (
        index.one(member, RDF[p]) for p in ("subject", "predicate", "object")
    )
    if (
        isinstance(subject, RdfIri | BlankNode)
        and isinstance(predicate, RdfIri)
        and value is not None
    ):
        return RdfTriple(subject, predicate, value)
    return None
