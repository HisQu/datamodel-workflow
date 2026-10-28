"""The assertion graph of an extraction result that holds instance data (K-9): the
individuals and their statements, each traced to the exact spans that say it. A pure
function of facts and IRIs.

- The **ABox** is written as itself: `<entity> a <class> ; <property> <value>`, so a viewer
  such as ResearchSpace shows individuals without knowing DMW. Every individual the agent
  named `entity:<local>` gets the IRI `{base}/extractions/{thread}/{entry}/entities/{local}`
  of its lineage's first result (Q-118 (b)); no individual is matched with another.
- Each **statement** is an `oa:Annotation` and the core ontology's assertion. It has one
  target per evidence span (position and quote selectors on the segment version) and one
  `rdf:Statement` per triple it says, so NFR-3 can be checked in SPARQL: no triple of the
  ABox lacks a statement with a target.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.data.knowledge.graphs.ntriples import read_ntriples
from dmw.kernel.instance_iris import LOCAL_ENTITY_NAMESPACE
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import (
    DCTERMS,
    OA,
    RDF,
    RDF_TYPE,
    RDFS,
    XSD_NON_NEGATIVE_INTEGER,
)
from dmw.kernel.refs import SegmentRef, ThreadEntryRef, VersionRef

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.kernel.rdf import Term


def named_triples(facts: ExtractionFacts, iris: KnowledgeIris) -> list[list[tuple[Iri, Iri, Term]]]:
    """Each statement's triples, with every `entity:<local>` replaced by the stable IRI of
    its lineage's first result (Q-118 (b))."""
    instance = facts.instance_data
    if instance is None:
        message = "named_triples needs facts with instance data"
        raise ValueError(message)
    lineage = ThreadEntryRef.parse(instance.entity_root) if instance.entity_root else facts.source

    def named(term: Term) -> Term:
        if isinstance(term, Iri) and term.value.startswith(LOCAL_ENTITY_NAMESPACE):
            return iris.extracted_entity(
                lineage.thread_id,
                lineage.entry_number,
                term.value.removeprefix(LOCAL_ENTITY_NAMESPACE),
            )
        return term

    result: list[list[tuple[Iri, Iri, Term]]] = []
    for statement in instance.statements:
        triples: list[tuple[Iri, Iri, Term]] = []
        for line in statement.triples:
            subject, predicate, value = read_ntriples(line)
            named_subject = named(subject)
            if not isinstance(named_subject, Iri):
                message = "a statement's subject is an IRI"
                raise TypeError(message)
            triples.append((named_subject, predicate, named(value)))
        result.append(triples)
    return result


def instance_data_quads(
    facts: ExtractionFacts,
    mapping: ProvenanceMapping,
    iris: KnowledgeIris,
    *,
    document: VersionRef | None = None,
) -> list[Quad]:
    """The assertion graph; with `document`, only what is said on that document version: the
    statements with evidence there, each with only its targets there, numbered as in the
    whole graph (a result of several documents, such as a selection's)."""
    instance = facts.instance_data
    if instance is None:
        message = "instance_data_quads needs facts with instance data"
        raise ValueError(message)
    source = facts.key
    graph = iris.extraction(source)
    assertion_class = Iri(mapping.terms.assertion_class)
    source_property = Iri(mapping.terms.source_property)
    fragment_class = Iri(mapping.terms.fragment_class)
    quads: list[Quad] = []

    def add(subject: Iri, predicate: Iri, value: Term) -> None:
        quads.append(Quad(subject, predicate, value, graph))

    triples_of = named_triples(facts, iris)
    for number, statement in enumerate(instance.statements, start=1):
        evidence = [
            (index, span)
            for index, span in enumerate(statement.evidence, start=1)
            if document is None or SegmentRef.parse(span.segment).document == document
        ]
        if not evidence:
            continue
        node = iris.statement(source, number)
        add(node, RDF_TYPE, OA["Annotation"])
        add(node, RDF_TYPE, assertion_class)
        add(node, OA["motivatedBy"], OA["describing"])
        if statement.note:
            add(node, RDFS["comment"], Literal(statement.note))
        for index, span in evidence:
            target = iris.statement_target(source, number, index)
            position = target.child("position")
            quote = target.child("quote")
            add(node, OA["hasTarget"], target)
            add(node, source_property, target)
            add(target, RDF_TYPE, OA["SpecificResource"])
            add(target, RDF_TYPE, fragment_class)
            add(target, OA["hasSource"], iris.segment(SegmentRef.parse(span.segment)))
            add(target, OA["hasSelector"], position)
            add(target, OA["hasSelector"], quote)
            add(position, RDF_TYPE, OA["TextPositionSelector"])
            add(position, OA["start"], Literal(str(span.start), XSD_NON_NEGATIVE_INTEGER))
            add(position, OA["end"], Literal(str(span.end), XSD_NON_NEGATIVE_INTEGER))
            add(quote, RDF_TYPE, OA["TextQuoteSelector"])
            add(quote, OA["exact"], Literal(span.quote))
        for index, (subject, predicate, value) in enumerate(triples_of[number - 1], start=1):
            add(subject, predicate, value)
            triple = iris.statement_triple(source, number, index)
            add(triple, RDF_TYPE, RDF["Statement"])
            add(triple, RDF["subject"], subject)
            add(triple, RDF["predicate"], predicate)
            add(triple, RDF["object"], value)
            add(triple, DCTERMS["isPartOf"], node)
    return quads
