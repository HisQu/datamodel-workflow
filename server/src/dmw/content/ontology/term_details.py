"""Everything the ontology browser shows about one term at one model version. Pure.

The term card (model_graph.py) is what agents need; a person reading or editing a term
needs more: every label and definition with the exact triple that states it and the
modules that hold it (so an edit can name what it replaces), the term's direct children,
its restrictions in parts that can be put into plain words, and its own triples as
Turtle (the slice of depth 0, reads.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.class_expressions import (
    CLASS_AXIOMS,
    ClassAxiom,
    ExpressionKind,
    blank_index,
    expression,
)
from dmw.content.ontology.model_graph import (
    DEFINITION_PREDICATES,
    LABEL_PREDICATES,
    PARENT_PREDICATES,
)
from dmw.content.ontology.reads import ontology_slice
from dmw.content.rdf.terms import (
    RDF_LANG_STRING,
    RDF_TYPE,
    XSD_STRING,
    BlankNode,
    Iri,
    Literal,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.rdf.terms import RdfTriple
    from dmw.kernel.refs import VersionRef


class RestrictionConstraint(StrEnum):
    SOME_VALUES_FROM = "some_values_from"
    ALL_VALUES_FROM = "all_values_from"
    HAS_VALUE = "has_value"
    MIN_CARDINALITY = "min_cardinality"
    MAX_CARDINALITY = "max_cardinality"
    EXACT_CARDINALITY = "exact_cardinality"


_CONSTRAINT_OF_KIND: Final = {
    ExpressionKind.SOME: RestrictionConstraint.SOME_VALUES_FROM,
    ExpressionKind.ONLY: RestrictionConstraint.ALL_VALUES_FROM,
    ExpressionKind.VALUE: RestrictionConstraint.HAS_VALUE,
    ExpressionKind.MIN: RestrictionConstraint.MIN_CARDINALITY,
    ExpressionKind.MAX: RestrictionConstraint.MAX_CARDINALITY,
    ExpressionKind.EXACTLY: RestrictionConstraint.EXACT_CARDINALITY,
}
_AXIOM_ORDER: Final = tuple(ClassAxiom)
_CONSTRAINT_ORDER: Final = tuple(RestrictionConstraint)


@dataclass(frozen=True, slots=True)
class TermStatement:
    """One label or definition triple about the term, exactly as stored."""

    predicate: str
    text: str
    language: str | None
    datatype: str | None
    """`None` for plain and language strings; otherwise the literal's datatype IRI."""
    modules: tuple[VersionRef, ...]
    """The modules holding the triple, in listing order."""


@dataclass(frozen=True, slots=True)
class TermRestriction:
    """A named-property restriction on a class, e.g. "lives in some Monastery"."""

    axiom: ClassAxiom
    on_property: str
    constraint: RestrictionConstraint
    filler: str | None
    """The class, individual IRI or literal text; `None` when it is a class expression
    of its own (shown in the Turtle) or a cardinality without a class."""
    filler_is_iri: bool
    cardinality: int | None


@dataclass(frozen=True, slots=True)
class TermDetails:
    term: OntologyTerm
    declared_in: tuple[VersionRef, ...]
    labels: tuple[TermStatement, ...]
    definitions: tuple[TermStatement, ...]
    children: tuple[str, ...]
    restrictions: tuple[TermRestriction, ...]
    turtle: str
    triple_count: int


def term_details(model: ModelGraph, iri: str) -> TermDetails | None:
    """The details of a declared term; `None` if the model declares no term `iri`."""
    term = model.terms.get(iri)
    if term is None:
        return None
    subject = Iri(iri)
    own = [triple for triple in model.triples if triple.subject == subject]
    sliced = ontology_slice(model, [iri], depth=0)
    return TermDetails(
        term=term,
        declared_in=_modules_holding(model, (t for t in own if t.predicate == RDF_TYPE)),
        labels=_statements(model, own, LABEL_PREDICATES),
        definitions=_statements(model, own, DEFINITION_PREDICATES),
        children=tuple(
            sorted(
                {
                    triple.subject.value
                    for triple in model.triples
                    if triple.predicate in PARENT_PREDICATES
                    and triple.object == subject
                    and isinstance(triple.subject, Iri)
                }
            )
        ),
        restrictions=_restrictions(model.triples, own),
        turtle=sliced.turtle,
        triple_count=sliced.triple_count,
    )


def _modules_holding(model: ModelGraph, triples: Iterable[RdfTriple]) -> tuple[VersionRef, ...]:
    wanted = set(triples)
    return tuple(
        module.reference
        for module in model.modules
        if any(triple in module.graph.triples for triple in wanted)
    )


def _statements(
    model: ModelGraph, own: list[RdfTriple], predicates: tuple[Iri, ...]
) -> tuple[TermStatement, ...]:
    statements = [
        TermStatement(
            predicate=triple.predicate.value,
            text=triple.object.lexical_form,
            language=triple.object.language,
            datatype=None
            if triple.object.datatype in {XSD_STRING, RDF_LANG_STRING}
            else triple.object.datatype.value,
            modules=_modules_holding(model, (triple,)),
        )
        for triple in own
        if triple.predicate in predicates and isinstance(triple.object, Literal)
    ]
    order = {predicate.value: index for index, predicate in enumerate(predicates)}
    statements.sort(
        key=lambda statement: (
            order[statement.predicate],
            statement.language is not None,
            statement.language or "",
            statement.text,
        )
    )
    return tuple(statements)


def _restrictions(
    triples: frozenset[RdfTriple], own: list[RdfTriple]
) -> tuple[TermRestriction, ...]:
    """The term's own named-property restrictions, read by the one class-expression reader."""
    index = blank_index(triples)
    found: list[TermRestriction] = []
    for triple in own:
        axiom = CLASS_AXIOMS.get(triple.predicate)
        if axiom is None or not isinstance(triple.object, BlankNode):
            continue
        read = expression(triple.object, index)
        constraint = _CONSTRAINT_OF_KIND.get(read.kind)
        if constraint is None or read.on_property is None:
            continue
        filler = read.operands[0] if read.operands else None
        found.append(
            TermRestriction(
                axiom=axiom,
                on_property=read.on_property,
                constraint=constraint,
                filler=None if filler is None else (filler.iri or filler.text),
                filler_is_iri=filler is not None and filler.kind is ExpressionKind.NAMED,
                cardinality=read.cardinality,
            )
        )
    found.sort(
        key=lambda r: (
            _AXIOM_ORDER.index(r.axiom),
            r.on_property,
            _CONSTRAINT_ORDER.index(r.constraint),
            r.filler or "",
        )
    )
    return tuple(found)
