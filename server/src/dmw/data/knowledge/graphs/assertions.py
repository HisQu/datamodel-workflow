"""The assertion graph of one extraction result (K-3): what was extracted, and from which
exact span of which segment version. A pure function of facts, mapping and IRIs.

Every annotation is an `oa:Annotation` and the core ontology's assertion; its target is an
`oa:SpecificResource` and the core ontology's fragment, with a position and a quote
selector on the segment version. So every statement in the graph hangs off a node that
names its source (NFR-3, invariant 1).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.data.knowledge.graphs.instance_assertions import instance_data_quads
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import OA, RDF_TYPE, RDFS, XSD_NON_NEGATIVE_INTEGER
from dmw.kernel.refs import SegmentRef, VersionRef

if TYPE_CHECKING:
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.data.knowledge.model.facts import ExtractionFacts
    from dmw.kernel.rdf import Term


def assertion_quads(
    facts: ExtractionFacts, mapping: ProvenanceMapping, iris: KnowledgeIris
) -> list[Quad]:
    if facts.instance_data is not None:
        return instance_data_quads(facts, mapping, iris)
    source = facts.source
    graph = iris.extraction(source)
    label_list = VersionRef.parse(facts.label_list or "")
    terms_by_label = {label.key: label.ontology_terms for label in facts.labels}
    assertion_class = Iri(mapping.terms.assertion_class)
    source_property = Iri(mapping.terms.source_property)
    fragment_class = Iri(mapping.terms.fragment_class)
    quads: list[Quad] = []

    def add(subject: Iri, predicate: Iri, value: Term) -> None:
        quads.append(Quad(subject, predicate, value, graph))

    for number, annotation in enumerate(facts.annotations, start=1):
        node = iris.annotation(source, number)
        target = iris.target(source, number)
        position = iris.position_selector(source, number)
        quote = iris.quote_selector(source, number)
        add(node, RDF_TYPE, OA["Annotation"])
        add(node, RDF_TYPE, assertion_class)
        add(node, OA["motivatedBy"], OA["classifying"])
        add(node, OA["hasBody"], iris.label(label_list, annotation.label))
        for term in terms_by_label[annotation.label]:
            add(node, OA["hasBody"], Iri(term))
        add(node, OA["hasTarget"], target)
        add(node, source_property, target)
        if annotation.note:
            add(node, RDFS["comment"], Literal(annotation.note))
        add(target, RDF_TYPE, OA["SpecificResource"])
        add(target, RDF_TYPE, fragment_class)
        add(target, OA["hasSource"], iris.segment(SegmentRef.parse(annotation.segment)))
        add(target, OA["hasSelector"], position)
        add(target, OA["hasSelector"], quote)
        add(position, RDF_TYPE, OA["TextPositionSelector"])
        add(position, OA["start"], Literal(str(annotation.start), XSD_NON_NEGATIVE_INTEGER))
        add(position, OA["end"], Literal(str(annotation.end), XSD_NON_NEGATIVE_INTEGER))
        add(quote, RDF_TYPE, OA["TextQuoteSelector"])
        add(quote, OA["exact"], Literal(annotation.quote))
    return quads
