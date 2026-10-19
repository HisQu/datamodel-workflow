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

from dmw.content.ontology.model_graph import (
    DEFINITION_PREDICATES,
    LABEL_PREDICATES,
    PARENT_PREDICATES,
)
from dmw.content.ontology.reads import ontology_slice
from dmw.content.rdf.terms import (
    OWL_NAMESPACE,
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
    from dmw.content.rdf.terms import RdfTriple, Subject, Term
    from dmw.kernel.refs import VersionRef

_OWL_RESTRICTION: Final = Iri(f"{OWL_NAMESPACE}Restriction")
_OWL_ON_PROPERTY: Final = Iri(f"{OWL_NAMESPACE}onProperty")
_OWL_ON_CLASS: Final = Iri(f"{OWL_NAMESPACE}onClass")
_OWL_EQUIVALENT_CLASS: Final = Iri(f"{OWL_NAMESPACE}equivalentClass")
_RDFS_SUBCLASS_OF: Final = Iri("http://www.w3.org/2000/01/rdf-schema#subClassOf")


class RestrictionAxiom(StrEnum):
    """How a restriction relates to the term."""

    SUBCLASS_OF = "subclass_of"
    """Every member of the term meets it."""
    EQUIVALENT_CLASS = "equivalent_class"
    """Being a member of the term means meeting it."""


class RestrictionConstraint(StrEnum):
    SOME_VALUES_FROM = "some_values_from"
    ALL_VALUES_FROM = "all_values_from"
    HAS_VALUE = "has_value"
    MIN_CARDINALITY = "min_cardinality"
    MAX_CARDINALITY = "max_cardinality"
    EXACT_CARDINALITY = "exact_cardinality"


_CONSTRAINT_OF_PREDICATE: Final = {
    Iri(f"{OWL_NAMESPACE}someValuesFrom"): RestrictionConstraint.SOME_VALUES_FROM,
    Iri(f"{OWL_NAMESPACE}allValuesFrom"): RestrictionConstraint.ALL_VALUES_FROM,
    Iri(f"{OWL_NAMESPACE}hasValue"): RestrictionConstraint.HAS_VALUE,
    Iri(f"{OWL_NAMESPACE}minCardinality"): RestrictionConstraint.MIN_CARDINALITY,
    Iri(f"{OWL_NAMESPACE}minQualifiedCardinality"): RestrictionConstraint.MIN_CARDINALITY,
    Iri(f"{OWL_NAMESPACE}maxCardinality"): RestrictionConstraint.MAX_CARDINALITY,
    Iri(f"{OWL_NAMESPACE}maxQualifiedCardinality"): RestrictionConstraint.MAX_CARDINALITY,
    Iri(f"{OWL_NAMESPACE}cardinality"): RestrictionConstraint.EXACT_CARDINALITY,
    Iri(f"{OWL_NAMESPACE}qualifiedCardinality"): RestrictionConstraint.EXACT_CARDINALITY,
}
_AXIOM_ORDER: Final = tuple(RestrictionAxiom)
_CONSTRAINT_ORDER: Final = tuple(RestrictionConstraint)
_CARDINALITY_CONSTRAINTS: Final = frozenset(
    {
        RestrictionConstraint.MIN_CARDINALITY,
        RestrictionConstraint.MAX_CARDINALITY,
        RestrictionConstraint.EXACT_CARDINALITY,
    }
)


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

    axiom: RestrictionAxiom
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
    by_subject: dict[Subject, dict[Iri, list[Term]]] = {}
    for triple in triples:
        if isinstance(triple.subject, BlankNode):
            by_subject.setdefault(triple.subject, {}).setdefault(triple.predicate, []).append(
                triple.object
            )
    found: list[TermRestriction] = []
    for triple in own:
        if not isinstance(triple.object, BlankNode):
            continue
        if triple.predicate == _RDFS_SUBCLASS_OF:
            axiom = RestrictionAxiom.SUBCLASS_OF
        elif triple.predicate == _OWL_EQUIVALENT_CLASS:
            axiom = RestrictionAxiom.EQUIVALENT_CLASS
        else:
            continue
        restriction = _restriction(axiom, by_subject.get(triple.object, {}))
        if restriction is not None:
            found.append(restriction)
    found.sort(
        key=lambda r: (
            _AXIOM_ORDER.index(r.axiom),
            r.on_property,
            _CONSTRAINT_ORDER.index(r.constraint),
            r.filler or "",
        )
    )
    return tuple(found)


def _restriction(axiom: RestrictionAxiom, objects: dict[Iri, list[Term]]) -> TermRestriction | None:
    on_property = _single(objects.get(_OWL_ON_PROPERTY))
    if _OWL_RESTRICTION not in objects.get(RDF_TYPE, []) or not isinstance(on_property, Iri):
        return None
    for predicate, constraint in _CONSTRAINT_OF_PREDICATE.items():
        value = _single(objects.get(predicate))
        if value is None:
            continue
        if constraint in _CARDINALITY_CONSTRAINTS:
            if not isinstance(value, Literal) or not value.lexical_form.isdigit():
                return None
            on_class = _single(objects.get(_OWL_ON_CLASS))
            return TermRestriction(
                axiom=axiom,
                on_property=on_property.value,
                constraint=constraint,
                filler=on_class.value if isinstance(on_class, Iri) else None,
                filler_is_iri=isinstance(on_class, Iri),
                cardinality=int(value.lexical_form),
            )
        return TermRestriction(
            axiom=axiom,
            on_property=on_property.value,
            constraint=constraint,
            filler=_filler_text(value),
            filler_is_iri=isinstance(value, Iri),
            cardinality=None,
        )
    return None


def _single(values: list[Term] | None) -> Term | None:
    return values[0] if values is not None and len(values) == 1 else None


def _filler_text(value: Term) -> str | None:
    match value:
        case Iri(value=iri):
            return iri
        case Literal(lexical_form=text):
            return text
        case BlankNode():
            return None
