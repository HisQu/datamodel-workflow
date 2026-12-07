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

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.data.knowledge.graphs.ntriples import read_ntriples, with_iris_renamed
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
    from dmw.data.knowledge.domain.facts import (
        ExtractionFacts,
        InstanceDataFacts,
        RecordedStatement,
    )
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
    from dmw.kernel.ids import ItemId
    from dmw.kernel.rdf import Term
    from dmw.kernel.refs import ResultKey


@dataclass(frozen=True, slots=True)
class DocumentUse:
    """What a result says on one of its documents (F88's filters)."""

    labels: frozenset[str]
    """The label keys of its annotations on the document."""
    terms: frozenset[Iri]
    """The model terms it uses there: the classes and properties of the statements whose
    evidence is on the document, or the terms the labels used there stand for."""
    texts: frozenset[str] = frozenset()
    """The literal values of the statements whose evidence is on the document, for a search
    in attached statements (F141; Simeon's T-/A-box search). An annotation set has none: its
    quotes are the document's own text."""
    label_uses: frozenset[LabelUse] = frozenset()
    """What each annotation's label marks and where, for a search limited to one kind of
    segment (F141) or by a label's value (Simeon's search)."""


@dataclass(frozen=True, slots=True)
class LabelUse:
    """One annotation's label key, the kinds of segment it lies in (its segment's parents
    included) and the text it marks."""

    key: str
    segment_types: frozenset[str]
    quote: str


def uses_by_document(facts: ExtractionFacts) -> dict[ItemId, DocumentUse]:
    """Each document the result names, with what it says on that document alone: a batch's
    labels and statements count only where their spans are. A document without one keeps
    an empty use."""
    named = {
        VersionRef.parse(document).item_id for document in facts.documents or (facts.document,)
    }
    labels: dict[ItemId, set[str]] = {document: set() for document in named}
    terms: dict[ItemId, set[Iri]] = {document: set() for document in named}
    texts: dict[ItemId, set[str]] = {document: set() for document in named}
    marks: dict[ItemId, set[LabelUse]] = {document: set() for document in named}
    if facts.instance_data is None:
        label_terms = {label.key: label.ontology_terms for label in facts.labels}
        for annotation in facts.annotations:
            segment = SegmentRef.parse(annotation.segment)
            document = segment.document.item_id
            labels[document].add(annotation.label)
            terms[document].update(Iri(term) for term in label_terms.get(annotation.label, ()))
            marks[document].add(
                LabelUse(
                    annotation.label,
                    frozenset(step.segment_type for step in segment.segment_path.steps),
                    annotation.quote,
                )
            )
    else:
        for statement in facts.instance_data.statements:
            used = set(_statement_terms(statement.triples))
            said = set(_statement_texts(statement.triples))
            for evidence in statement.evidence:
                document = SegmentRef.parse(evidence.segment).document.item_id
                terms[document].update(used)
                texts[document].update(said)
    return {
        document: DocumentUse(
            frozenset(labels[document]),
            frozenset(terms[document]),
            frozenset(texts[document]),
            frozenset(marks[document]),
        )
        for document in named
    }


def _statement_terms(triples: tuple[str, ...]) -> list[Iri]:
    """The classes individuals are typed with, and the other properties."""
    found: list[Iri] = []
    for line in triples:
        _, predicate, value = read_ntriples(line)
        if predicate != RDF_TYPE:
            found.append(predicate)
        elif isinstance(value, Iri):
            found.append(value)
    return found


def _statement_texts(triples: tuple[str, ...]) -> list[str]:
    """The lexical forms of the literal values the statement says."""
    return [
        value.lexical
        for _, _, value in map(read_ntriples, triples)
        if isinstance(value, Literal) and value.lexical.strip()
    ]


def named_triples(facts: ExtractionFacts, iris: KnowledgeIris) -> list[list[tuple[Iri, Iri, Term]]]:
    """Each statement's triples, with every `entity:<local>` replaced by the stable IRI of
    its lineage's first result (Q-118 (b))."""
    instance = _instance(facts)
    return [
        _named_triples(facts.source, instance, iris, number)
        for number in range(1, len(instance.statements) + 1)
    ]


def naming_lineage(source: ThreadEntryRef, instance: InstanceDataFacts) -> ThreadEntryRef:
    """The result whose individuals `instance` keeps (Q-118 (b)): its lineage's first, else
    its own entry."""
    return ThreadEntryRef.parse(instance.entity_root) if instance.entity_root else source


def named_under(
    statement: RecordedStatement, lineage: ThreadEntryRef, iris: KnowledgeIris
) -> RecordedStatement:
    """`statement` with each individual it creates named by its stable IRI under `lineage`,
    as recording that lineage names it, so it keeps them when it joins another result."""

    def named(iri: str) -> str:
        local = iri.removeprefix(LOCAL_ENTITY_NAMESPACE)
        if local == iri:
            return iri
        return iris.extracted_entity(lineage.thread_id, lineage.entry_number, local).value

    lines = tuple(with_iris_renamed(line, named) for line in statement.triples)
    return statement.model_copy(update={"triples": lines})


def _named_triples(
    source: ThreadEntryRef, instance: InstanceDataFacts, iris: KnowledgeIris, number: int
) -> list[tuple[Iri, Iri, Term]]:
    lineage = naming_lineage(source, instance)

    def named(term: Term) -> Term:
        if isinstance(term, Iri) and term.value.startswith(LOCAL_ENTITY_NAMESPACE):
            return iris.extracted_entity(
                lineage.thread_id,
                lineage.entry_number,
                term.value.removeprefix(LOCAL_ENTITY_NAMESPACE),
            )
        return term

    triples: list[tuple[Iri, Iri, Term]] = []
    for line in instance.statements[number - 1].triples:
        subject, predicate, value = read_ntriples(line)
        named_subject = named(subject)
        if not isinstance(named_subject, Iri):
            message = "a statement's subject is an IRI"
            raise TypeError(message)
        triples.append((named_subject, predicate, named(value)))
    return triples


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
    return [
        quad
        for number in range(1, len(_instance(facts).statements) + 1)
        for quad in statement_quads(facts, mapping, iris, number, document=document)
    ]


def statement_quads(
    facts: ExtractionFacts,
    mapping: ProvenanceMapping,
    iris: KnowledgeIris,
    number: int,
    *,
    document: VersionRef | None = None,
) -> list[Quad]:
    """One statement of the assertion graph, the graph's unit (K-9): its annotation, its
    targets (with `document`, those on that version; none there, nothing) and its triples,
    reified. The graph is the union of its statements."""
    return instance_statement_quads(
        facts.key, _instance(facts), mapping, iris, number, document=document
    )


def instance_statement_quads(  # noqa: PLR0913 - the statement's result, its data and the writer's terms
    source: ResultKey,
    instance: InstanceDataFacts,
    mapping: ProvenanceMapping,
    iris: KnowledgeIris,
    number: int,
    *,
    document: VersionRef | None = None,
) -> list[Quad]:
    """`statement_quads` of instance data under the result key `source`, recorded or not: a
    Run's draft output is read with the IRIs recording it would give (M4)."""
    statement = instance.statements[number - 1]
    evidence = [
        (index, span)
        for index, span in enumerate(statement.evidence, start=1)
        if document is None or SegmentRef.parse(span.segment).document == document
    ]
    if not evidence:
        return []
    graph = iris.extraction(source)
    quads: list[Quad] = []

    def add(subject: Iri, predicate: Iri, value: Term) -> None:
        quads.append(Quad(subject, predicate, value, graph))

    node = iris.statement(source, number)
    add(node, RDF_TYPE, OA["Annotation"])
    add(node, RDF_TYPE, Iri(mapping.terms.assertion_class))
    add(node, OA["motivatedBy"], OA["describing"])
    if statement.note:
        add(node, RDFS["comment"], Literal(statement.note))
    for index, span in evidence:
        target = iris.statement_target(source, number, index)
        position = target.child("position")
        quote = target.child("quote")
        add(node, OA["hasTarget"], target)
        add(node, Iri(mapping.terms.source_property), target)
        add(target, RDF_TYPE, OA["SpecificResource"])
        add(target, RDF_TYPE, Iri(mapping.terms.fragment_class))
        add(target, OA["hasSource"], iris.segment(SegmentRef.parse(span.segment)))
        add(target, OA["hasSelector"], position)
        add(target, OA["hasSelector"], quote)
        add(position, RDF_TYPE, OA["TextPositionSelector"])
        add(position, OA["start"], Literal(str(span.start), XSD_NON_NEGATIVE_INTEGER))
        add(position, OA["end"], Literal(str(span.end), XSD_NON_NEGATIVE_INTEGER))
        add(quote, RDF_TYPE, OA["TextQuoteSelector"])
        add(quote, OA["exact"], Literal(span.quote))
    for index, (subject, predicate, value) in enumerate(
        _named_triples(
            ThreadEntryRef(source.thread_id, source.entry_number), instance, iris, number
        ),
        start=1,
    ):
        add(subject, predicate, value)
        triple = iris.statement_triple(source, number, index)
        add(triple, RDF_TYPE, RDF["Statement"])
        add(triple, RDF["subject"], subject)
        add(triple, RDF["predicate"], predicate)
        add(triple, RDF["object"], value)
        add(triple, DCTERMS["isPartOf"], node)
    return quads


def _instance(facts: ExtractionFacts) -> InstanceDataFacts:
    if facts.instance_data is None:
        message = "the instance-data graph needs facts with instance data"
        raise ValueError(message)
    return facts.instance_data
