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
)
from dmw.data.knowledge.graphs.regest_anchors import GraphIndex, anchors_for, sources_in
from dmw.data.knowledge.graphs.regest_values import RegestNode, RegestRelation, RegestView
from dmw.kernel.rdf_vocabularies import DCTERMS, RDF, RDF_TYPE, RDFS

if TYPE_CHECKING:
    from dmw.content.public.process import AboxView
    from dmw.content.public.project import CanonicalGraph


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
    nodes: list[RegestNode] = []
    for key in sorted(index.rows):
        classes = tuple(v.value for v in index.objects(key, RDF_TYPE) if isinstance(v, RdfIri))
        roles = profile.classify(classes, tbox)
        if not roles:
            continue
        members: list[RdfTriple] = []
        for member in sorted(index.rows):
            if key not in [index.key(v) for v in index.objects(member, DCTERMS["isPartOf"])]:
                continue
            subject, predicate, value = (
                index.one(member, RDF[p]) for p in ("subject", "predicate", "object")
            )
            if (
                isinstance(subject, RdfIri | BlankNode)
                and isinstance(predicate, RdfIri)
                and value is not None
            ):
                members.append(RdfTriple(subject, predicate, value))
        nodes.append(
            RegestNode(
                key,
                roles,
                classes,
                _label(index, key, language)
                or next((names[c] for c in classes if c in names), None),
                anchors_for(index, key, sources),
                tuple(members),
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
