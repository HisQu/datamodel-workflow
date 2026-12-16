"""The one regest projection (IM-DOCUMENTS; M4): a document's statements as their graphs hold
them, by individual, row and term, for recorded results and a Run's draft output alike. A
pure function of the graphs, the data-model graphs and the reader's language."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from math import inf
from typing import TYPE_CHECKING, Final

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
from dmw.data.knowledge.graphs.regest_anchors import (
    GraphIndex,
    anchors_for,
    sources_in,
    targets_of,
)
from dmw.data.knowledge.graphs.regest_values import (
    IndividualValue,
    LiteralValue,
    RegestAnchor,
    RegestDocument,
    RegestIndividual,
    RegestResult,
    RegestRow,
    RegestSource,
    RegestStatement,
    RegestTerm,
    RegestValue,
    RegestView,
    TermValue,
)
from dmw.kernel.rdf_vocabularies import DCTERMS, RDF, RDF_TYPE, RDFS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from dmw.content.public.project import CanonicalGraph, OntologyTerm
    from dmw.data.knowledge.domain.facts import InstanceDataFacts
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.kernel.refs import VersionRef


NAME_PREDICATES: Final = frozenset({RDFS["label"].value, SKOS_NAMESPACE + "prefLabel"})
"""Predicates that name an individual or a term: its name, not a row."""
_NOTE: Final = re.compile(r"\s*\(([^()]*)\)$")


@dataclass(frozen=True, slots=True)
class NumberedStatement:
    number: int
    key: str
    members: tuple[str, ...]
    """Its `rdf:Statement` members, in the writer's order."""
    targets: tuple[str, ...]
    """Its OA targets, in the writer's order: its evidence reads in that order."""


@dataclass(frozen=True, slots=True)
class RegestResultGraph:
    """One result's graph on the document, its source text included, and how to read it."""

    source: str
    revision: str
    """The immutable name of these statements: a result key with its revision, or the entry
    that holds a draft."""
    model: str
    view: str | None
    graph: CanonicalGraph
    statements: tuple[NumberedStatement, ...]
    name_notes: tuple[str, ...] = ()
    """The view's words that mark a name's closing parenthesis as bookkeeping."""
    kind_properties: frozenset[str] = frozenset()
    """The view's properties that state an individual's kind besides `rdf:type`: their values
    are its classes in place of its types, not rows."""
    derived: CanonicalGraph | None = None
    """What follows from `graph` under the model's derivation rules (DR-2); `None`: nothing."""
    derived_problem: str | None = None


def preferred_text(texts: Iterable[RdfLiteral], language: str) -> RdfLiteral | None:
    """D's one language rule: the reader's language, else English, else untagged, else any
    other; the first given wins a tie."""
    return _preferred(texts, language, lambda text: text.language)


def _preferred[T](texts: Iterable[T], language: str, tag: Callable[[T], str | None]) -> T | None:
    return min(texts, key=lambda text: _rank(tag(text), language), default=None)


def _rank(tag: str | None, language: str) -> int:
    primary = None if tag is None else _primary(tag)
    if primary is not None and primary == _primary(language):
        return 0
    if primary == "en":
        return 1
    return 2 if primary is None else 3


def _primary(tag: str) -> str:
    return tag.lower().split("-")[0]


def without_notes(name: str, notes: Sequence[str]) -> str:
    """A name without a closing parenthesis that holds one of the view's note words."""
    note = _NOTE.search(name)
    if note is None or not any(word in note.group(1) for word in notes):
        return name
    return name[: note.start()]


def numbered_statements(
    graph: CanonicalGraph, iris: KnowledgeIris, result: ResultReference, data: InstanceDataFacts
) -> tuple[NumberedStatement, ...]:
    """A result's statements as its writer numbered them, members and targets in the writer's
    order (`KnowledgeIris`, one per recorded triple and span); one without members in this
    graph, such as one with no words on the document, is left out."""
    index = GraphIndex(graph.triples)
    parts = _members_by_wrapper(index)
    statements: list[NumberedStatement] = []
    for number, recorded in enumerate(data.statements, start=1):
        key = iris.statement(result, number).value
        if found := parts.get(key):
            members = _in_writers_order(
                found,
                (
                    iris.statement_triple(result, number, at).value
                    for at in range(1, len(recorded.triples) + 1)
                ),
            )
            targets = _in_writers_order(
                targets_of(index, key),
                (
                    iris.statement_target(result, number, at).value
                    for at in range(1, len(recorded.evidence) + 1)
                ),
            )
            statements.append(NumberedStatement(number, key, members, targets))
    return tuple(statements)


def _in_writers_order(found: Iterable[str], issued: Iterable[str]) -> tuple[str, ...]:
    """`found` in the order the writer issued its keys, then any other by key."""
    keys = set(found)
    ordered = [key for key in issued if key in keys]
    return (*ordered, *sorted(keys - set(ordered)))


def wrapped_statements(graph: CanonicalGraph) -> tuple[NumberedStatement, ...]:
    """Every node with reified triples as members, by key: the statements of a graph no
    writer numbered, such as a worked example's."""
    index = GraphIndex(graph.triples)
    parts = {
        key: members
        for key, found in sorted(_members_by_wrapper(index).items())
        if (members := tuple(m for m in found if _member(index, m) is not None))
    }
    return tuple(
        NumberedStatement(number, key, members, targets_of(index, key))
        for number, (key, members) in enumerate(parts.items(), start=1)
    )


def regest_sources(abox: CanonicalGraph) -> tuple[RegestSource, ...]:
    """The source texts and parts a graph carries, for a regest's text."""
    return tuple(sources_in(GraphIndex(abox.triples)).values())


def project_regest_turtle(  # noqa: PLR0913 - an example's identity, its two graphs and view
    example: VersionRef,
    model: str,
    abox: bytes,
    tbox: ModelGraph,
    language: str,
    *,
    view: str | None = None,
    name_notes: tuple[str, ...] = (),
    kind_properties: frozenset[str] = frozenset(),
    maximum_triples: int,
) -> RegestView:
    """A worked example's Turtle, read by B's parser, as the same view. An example of plain
    assertions, with no statements of its own, reads as one statement of them all."""
    syntax = OxigraphRdfSyntax()
    triples = syntax.parse_turtle(abox, maximum_triples=maximum_triples).triples
    graph = canonical_graph(triples, syntax)
    if not wrapped_statements(graph):
        graph = canonical_graph([*triples, *_one_statement(graph, str(example))], syntax)
    statements = wrapped_statements(graph)
    result = RegestResultGraph(
        str(example), str(example), model, view, graph, statements, name_notes, kind_properties
    )
    return project_regest(example, regest_sources(graph), (result,), {model: tbox}, language)


def _one_statement(graph: CanonicalGraph, example: str) -> list[RdfTriple]:
    """Plain assertions, the source texts aside, as members of one statement of the example."""
    sources = sources_in(GraphIndex(graph.triples))
    statement = RdfIri(f"urn:dmw:example:{example}")
    reified: list[RdfTriple] = []
    asserted = [t for t in graph.sorted_triples() if GraphIndex.key(t.subject) not in sources]
    for at, triple in enumerate(asserted, start=1):
        member = RdfIri(f"{statement.value}/triples/{at}")
        reified += [
            RdfTriple(member, RdfIri(RDF["subject"].value), triple.subject),
            RdfTriple(member, RdfIri(RDF["predicate"].value), triple.predicate),
            RdfTriple(member, RdfIri(RDF["object"].value), triple.object),
            RdfTriple(member, RdfIri(DCTERMS["isPartOf"].value), statement),
        ]
    return reified


def project_regest(
    document: VersionRef,
    parts: tuple[RegestSource, ...],
    results: Sequence[RegestResultGraph],
    models: Mapping[str, ModelGraph],
    language: str,
) -> RegestView:
    """The view of `results` on `document`'s `parts`; each result's terms are read in its own
    data-model graph from `models`."""
    read = [_ReadResult(result, models.get(result.model)) for result in results]
    pools: dict[str | None, _Pool] = {}
    for item in read:
        view = item.result.view
        pools.setdefault(
            view, _Pool(view, item.result.name_notes, item.result.kind_properties)
        ).gather(item)
    projected = tuple(
        RegestResult(
            item.result.source,
            item.result.revision,
            item.result.model,
            item.result.view,
            tuple(item.statement(s, pools[item.result.view], language) for s in item.statements),
            item.derived_rows(pools[item.result.view]),
            item.result.derived_problem,
        )
        for item in read
    )
    return RegestView(
        RegestDocument(str(document.item_id), str(document.version)),
        parts,
        projected,
        tuple(found for pool in pools.values() for found in pool.individuals(language)),
        _terms(read, language),
    )


@dataclass(frozen=True, slots=True)
class _Said:
    """A statement as read from its graph, before its values are told apart."""

    number: int
    key: str
    note: str
    triples: tuple[RdfTriple, ...]
    evidence: tuple[RegestAnchor, ...]
    anchors: tuple[RegestAnchor, ...]


class _ReadResult:
    def __init__(self, result: RegestResultGraph, model: ModelGraph | None) -> None:
        self.result = result
        index = GraphIndex(result.graph.triples)
        self.cards: Mapping[str, OntologyTerm] = model.terms if model is not None else {}
        sources = sources_in(index)
        self.statements = tuple(
            self._said(index, sources, statement) for statement in result.statements
        )

    def _said(
        self, index: GraphIndex, sources: dict[str, RegestSource], statement: NumberedStatement
    ) -> _Said:
        triples = tuple(t for m in statement.members if (t := _member(index, m)) is not None)
        note = index.one(statement.key, RDFS["comment"])
        anchors = anchors_for(index, statement.targets, sources)
        evidence = tuple(
            _with_words(anchor, sources) for anchor in anchors if anchor.status == "placed"
        )
        return _Said(
            statement.number,
            statement.key,
            note.lexical_form if isinstance(note, RdfLiteral) else "",
            triples,
            evidence,
            anchors,
        )

    def key(self, value: RdfIri | BlankNode) -> str:
        if isinstance(value, BlankNode):
            return f"_:{self.result.source}/{value.label}"
        return value.value

    def is_term(self, iri: str) -> bool:
        """A term of the data model's whole closure, as B's term cards list it."""
        return iri in self.cards

    def statement(self, said: _Said, pool: _Pool, language: str) -> RegestStatement:
        subjects: dict[str, None] = {}
        rows: list[RegestRow] = []
        for triple in said.triples:
            subject = self.key(triple.subject)
            subjects[subject] = None
            predicate = triple.predicate.value
            if pool.types(triple) or predicate in NAME_PREDICATES:
                continue
            rows.append(RegestRow(subject, predicate, self._value(triple.object, pool)))
        return RegestStatement(
            said.number,
            said.key,
            said.note,
            tuple(subjects),
            _in_one_language(rows, language),
            said.evidence,
            said.anchors,
            tuple(n_triples_line(t) for t in said.triples),
        )

    def derived_rows(self, pool: _Pool) -> tuple[RegestRow, ...]:
        derived = self.result.derived
        if derived is None:
            return ()
        rows = (
            RegestRow(
                self.key(triple.subject), triple.predicate.value, self._value(triple.object, pool)
            )
            for triple in derived.triples
            if not pool.types(triple) and triple.predicate.value not in NAME_PREDICATES
        )
        return tuple(sorted(rows, key=lambda row: (row.subject, row.predicate, str(row.value))))

    def _value(self, value: RdfIri | BlankNode | RdfLiteral, pool: _Pool) -> RegestValue:
        if isinstance(value, RdfLiteral):
            return LiteralValue(value.lexical_form, value.datatype.value, value.language)
        key = self.key(value)
        if key in pool.found or not self.is_term(key):
            return IndividualValue(key)
        return TermValue(key)


@dataclass(slots=True)
class _Found:
    key: str
    first: int
    classes: dict[str, None] = field(default_factory=dict)
    kinds: dict[str, None] = field(default_factory=dict)
    """The kinds the view's kind properties state for it, which it reads as in place of
    `classes`."""
    labels: list[RdfLiteral] = field(default_factory=list)
    words: str | None = None
    mentions: dict[RegestAnchor, None] = field(default_factory=dict)
    start: float = inf


class _Pool:
    """The individuals of the results that read with one view."""

    def __init__(self, view: str | None, notes: tuple[str, ...], kinds: frozenset[str]) -> None:
        self.view = view
        self.notes = notes
        self.kinds = kinds
        self.found: dict[str, _Found] = {}

    def types(self, triple: RdfTriple) -> bool:
        """Whether `triple` gives its subject a class: `rdf:type`, or one of the view's kind
        properties with a term as its value."""
        predicate = triple.predicate.value
        return predicate == RDF_TYPE.value or (
            predicate in self.kinds and isinstance(triple.object, RdfIri)
        )

    def gather(self, item: _ReadResult) -> None:
        for said in item.statements:
            for triple in said.triples:
                key = item.key(triple.subject)
                found = self.found.setdefault(key, _Found(key, len(self.found)))
                value, predicate = triple.object, triple.predicate.value
                if self.types(triple) and isinstance(value, RdfIri):
                    typed = found.classes if predicate == RDF_TYPE.value else found.kinds
                    typed[value.value] = None
                    if found.words is None and said.evidence:
                        found.words = " … ".join(a.quote or "" for a in said.evidence)
                if predicate in NAME_PREDICATES and isinstance(value, RdfLiteral):
                    found.labels.append(value)
                found.mentions.update(dict.fromkeys(said.evidence))
                found.start = min([found.start, *(a.start or 0 for a in said.evidence)])

    def individuals(self, language: str) -> tuple[RegestIndividual, ...]:
        """In the order their first words come in the text; those without words last."""
        ordered = sorted(self.found.values(), key=lambda found: (found.start, found.first))
        return tuple(self._individual(found, language) for found in ordered)

    def _individual(self, found: _Found, language: str) -> RegestIndividual:
        label = preferred_text(found.labels, language)
        return RegestIndividual(
            found.key,
            self.view,
            tuple(found.kinds or found.classes),
            None if label is None else without_notes(label.lexical_form, self.notes),
            found.words,
            tuple(found.mentions),
        )


def _in_one_language(rows: list[RegestRow], language: str) -> tuple[RegestRow, ...]:
    """A text given in several languages reads in one, the reader's where it has it
    (document-view.md: two languages never run together)."""
    tags: dict[tuple[str, str], list[str]] = {}
    for row in rows:
        if isinstance(row.value, LiteralValue) and row.value.language is not None:
            tags.setdefault((row.subject, row.predicate), []).append(row.value.language)
    chosen = {
        pair: min(found, key=lambda tag: _rank(tag, language)) for pair, found in tags.items()
    }
    return tuple(
        row
        for row in rows
        if not isinstance(row.value, LiteralValue)
        or row.value.language is None
        or row.value.language == chosen[row.subject, row.predicate]
    )


def _terms(read: Sequence[_ReadResult], language: str) -> tuple[RegestTerm, ...]:
    """Each class and property the results use, and every term above one, in the data-model
    version each is read in: the parents a view's class rules walk."""
    used: dict[tuple[str, str], _ReadResult] = {}
    for item in read:
        pending: list[str] = []
        for said in item.statements:
            for triple in said.triples:
                pending.append(triple.predicate.value)
                value = triple.object
                if isinstance(value, RdfIri) and (
                    triple.predicate.value == RDF_TYPE.value or item.is_term(value.value)
                ):
                    pending.append(value.value)
        while pending:
            iri = pending.pop()
            if (item.result.model, iri) not in used:
                used[item.result.model, iri] = item
                card = item.cards.get(iri)
                pending.extend(card.parents if card is not None else ())
    terms: list[RegestTerm] = []
    for (model, iri), item in sorted(used.items(), key=lambda pair: pair[0]):
        card = item.cards.get(iri)
        label = None if card is None else _preferred(card.labels, language, lambda t: t.language)
        parents = () if card is None else card.parents
        terms.append(RegestTerm(model, iri, None if label is None else label.text, parents))
    return tuple(terms)


def _with_words(anchor: RegestAnchor, sources: Mapping[str, RegestSource]) -> RegestAnchor:
    """A placed anchor with its words: its quote, else the source's own words there."""
    if anchor.quote is not None:
        return anchor
    text = sources[anchor.source or ""]
    offset = text.start or 0
    return replace(
        anchor, quote=text.text[(anchor.start or 0) - offset : (anchor.end or 0) - offset]
    )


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
