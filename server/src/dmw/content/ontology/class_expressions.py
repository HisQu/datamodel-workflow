"""A class's definition as OWL class expressions, read from its triples. Pure.

The one reader of class expressions: a person sees what makes something a member of a class
(its `owl:equivalentClass` and `rdfs:subClassOf` axioms) as a whole, in words, never as the
blank nodes RDF spells it with. Intersections, unions, complements, enumerations and property
restrictions nest; anything else (an inverse property, a cycle, a missing list) is read as
`unreadable`, so a view says it can't show that part instead of showing a part of it. The term
browser's restrictions (`term_details`) read the same trees.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import RDFS_SUBCLASS_OF
from dmw.content.process.selectors import OntologyTermKind
from dmw.content.rdf.terms import (
    OWL_NAMESPACE,
    RDF_FIRST,
    RDF_LANG_STRING,
    RDF_NIL,
    RDF_REST,
    XSD_STRING,
    BlankNode,
    Iri,
    Literal,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Mapping

    from dmw.content.ontology.model_graph import ModelGraph, TermLabel
    from dmw.content.rdf.terms import RdfTriple, Subject, Term


class ClassAxiom(StrEnum):
    """How an expression relates to the class it defines."""

    SUBCLASS_OF = "subclass_of"
    """Every member of the class meets it."""
    EQUIVALENT_CLASS = "equivalent_class"
    """Being a member of the class means meeting it."""


class ExpressionKind(StrEnum):
    NAMED = "named"
    """A class, or in an enumeration or `value` an individual, by IRI."""
    LITERAL = "literal"
    AND = "and"
    OR = "or"
    NOT = "not"
    ONE_OF = "one_of"
    SOME = "some"
    ONLY = "only"
    VALUE = "value"
    MIN = "min"
    MAX = "max"
    EXACTLY = "exactly"
    UNREADABLE = "unreadable"


@dataclass(frozen=True, slots=True)
class ClassExpression:
    kind: ExpressionKind
    iri: str | None = None
    """For `named`."""
    text: str | None = None
    """For `literal`: its text as written."""
    language: str | None = None
    """For a `literal` in a language: its tag."""
    datatype: str | None = None
    """For a typed `literal`: its datatype, other than a plain or language string's."""
    on_property: str | None = None
    """For a restriction."""
    cardinality: int | None = None
    """For `min`, `max` and `exactly`."""
    operands: tuple[ClassExpression, ...] = ()
    """The parts of `and`, `or` and `one_of`; the one of `not`; a restriction's filler, none
    for a cardinality without a class."""

    def iris(self) -> Iterator[str]:
        """Every IRI it names, properties included."""
        if self.iri is not None:
            yield self.iri
        if self.on_property is not None:
            yield self.on_property
        for operand in self.operands:
            yield from operand.iris()


@dataclass(frozen=True, slots=True)
class DefinitionStatement:
    axiom: ClassAxiom
    expression: ClassExpression


@dataclass(frozen=True, slots=True)
class ClassDefinition:
    """A class's axioms, equivalences first, and the labels of every term they name."""

    statements: tuple[DefinitionStatement, ...]
    labels: Mapping[str, tuple[TermLabel, ...]]


_OWL_EQUIVALENT_CLASS: Final = Iri(f"{OWL_NAMESPACE}equivalentClass")
CLASS_AXIOMS: Final = {
    _OWL_EQUIVALENT_CLASS: ClassAxiom.EQUIVALENT_CLASS,
    RDFS_SUBCLASS_OF: ClassAxiom.SUBCLASS_OF,
}
"""The statements that relate a class to an expression, by predicate."""
_AXIOM_ORDER: Final = tuple(ClassAxiom)[::-1]
_LISTS: Final = {
    Iri(f"{OWL_NAMESPACE}intersectionOf"): ExpressionKind.AND,
    Iri(f"{OWL_NAMESPACE}unionOf"): ExpressionKind.OR,
    Iri(f"{OWL_NAMESPACE}oneOf"): ExpressionKind.ONE_OF,
}
_COMPLEMENT_OF: Final = Iri(f"{OWL_NAMESPACE}complementOf")
_ON_PROPERTY: Final = Iri(f"{OWL_NAMESPACE}onProperty")
_QUALIFIERS: Final = (Iri(f"{OWL_NAMESPACE}onClass"), Iri(f"{OWL_NAMESPACE}onDataRange"))
_FILLED: Final = {
    Iri(f"{OWL_NAMESPACE}someValuesFrom"): ExpressionKind.SOME,
    Iri(f"{OWL_NAMESPACE}allValuesFrom"): ExpressionKind.ONLY,
    Iri(f"{OWL_NAMESPACE}hasValue"): ExpressionKind.VALUE,
}
_COUNTED: Final = {
    Iri(f"{OWL_NAMESPACE}{name}"): kind
    for names, kind in (
        (("minCardinality", "minQualifiedCardinality"), ExpressionKind.MIN),
        (("maxCardinality", "maxQualifiedCardinality"), ExpressionKind.MAX),
        (("cardinality", "qualifiedCardinality"), ExpressionKind.EXACTLY),
    )
    for name in names
}
_UNREADABLE: Final = ClassExpression(ExpressionKind.UNREADABLE)

type BlankIndex = Mapping[Subject, list[RdfTriple]]
"""Each blank node's own triples."""


def blank_index(triples: Collection[RdfTriple]) -> BlankIndex:
    index: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in triples:
        if isinstance(triple.subject, BlankNode):
            index[triple.subject].append(triple)
    return index


def class_definitions(model: ModelGraph, iris: Collection[str]) -> Mapping[str, ClassDefinition]:
    """The definitions of the classes `iris` names, by IRI; one without axioms has none."""
    wanted = {Iri(iri) for iri in iris}
    own: defaultdict[str, list[tuple[ClassAxiom, Term]]] = defaultdict(list)
    for triple in model.triples:
        axiom = CLASS_AXIOMS.get(triple.predicate)
        subject, other = triple.subject, triple.object
        if axiom is None:
            continue
        if isinstance(subject, Iri) and subject in wanted:
            own[subject.value].append((axiom, other))
        # An equivalence holds both ways: one written from the expression's end defines it too.
        symmetric = axiom is ClassAxiom.EQUIVALENT_CLASS and subject != other
        if symmetric and isinstance(other, Iri) and other in wanted:
            own[other.value].append((axiom, subject))
    if not own:
        return {}
    index = blank_index(model.triples)
    found: dict[str, ClassDefinition] = {}
    for iri, axioms in own.items():
        statements = sorted(
            (DefinitionStatement(axiom, expression(node, index)) for axiom, node in axioms),
            key=lambda statement: (_AXIOM_ORDER.index(statement.axiom), repr(statement)),
        )
        named = {name for statement in statements for name in statement.expression.iris()}
        found[iri] = ClassDefinition(
            statements=tuple(statements),
            labels={name: term.labels for name in sorted(named) if (term := model.terms.get(name))},
        )
    return found


@dataclass(frozen=True, slots=True)
class DefinitionChange:
    """A class's definition at two versions; `None` where it has no axioms there."""

    before: ClassDefinition | None
    after: ClassDefinition | None


def definition_changes(
    base: ModelGraph, head: ModelGraph, iris: Collection[str]
) -> Mapping[str, DefinitionChange]:
    """The classes among `iris` whose axioms differ between `base` and `head`, by IRI."""
    classes = [
        iri
        for iri in iris
        if any(
            (term := model.terms.get(iri)) is not None and term.kind is OntologyTermKind.CLASS
            for model in (head, base)
        )
    ]
    before, after = class_definitions(base, classes), class_definitions(head, classes)
    return {
        iri: DefinitionChange(before.get(iri), after.get(iri))
        for iri in classes
        if _statements(before.get(iri)) != _statements(after.get(iri))
    }


def _statements(definition: ClassDefinition | None) -> tuple[DefinitionStatement, ...]:
    return definition.statements if definition is not None else ()


def expression(node: Term, index: BlankIndex) -> ClassExpression:
    """The class expression `node` stands for."""
    return _expression(node, index, frozenset())


def _expression(node: Term, index: BlankIndex, seen: frozenset[BlankNode]) -> ClassExpression:
    match node:
        case Iri(value=iri):
            return ClassExpression(ExpressionKind.NAMED, iri=iri)
        case Literal(lexical_form=text, language=language, datatype=datatype):
            plain = datatype in {XSD_STRING, RDF_LANG_STRING}
            return ClassExpression(
                ExpressionKind.LITERAL,
                text=text,
                language=language,
                datatype=None if plain else datatype.value,
            )
        case BlankNode() if node not in seen:
            return _anonymous(node, index, seen | {node})
        case _:
            return _UNREADABLE


def _anonymous(node: BlankNode, index: BlankIndex, seen: frozenset[BlankNode]) -> ClassExpression:
    objects: defaultdict[Iri, list[Term]] = defaultdict(list)
    for triple in index.get(node, []):
        objects[triple.predicate].append(triple.object)
    for predicate, kind in _LISTS.items():
        if (head := _single(objects.get(predicate))) is not None:
            members = tuple(_expression(item, index, seen) for item in list_items(head, index))
            return ClassExpression(kind, operands=members) if members else _UNREADABLE
    if (complement := _single(objects.get(_COMPLEMENT_OF))) is not None:
        return ClassExpression(ExpressionKind.NOT, operands=(_expression(complement, index, seen),))
    on_property = _single(objects.get(_ON_PROPERTY))
    if not isinstance(on_property, Iri):
        return _UNREADABLE
    return _restriction(on_property.value, objects, index, seen)


def _restriction(
    on_property: str,
    objects: Mapping[Iri, list[Term]],
    index: BlankIndex,
    seen: frozenset[BlankNode],
) -> ClassExpression:
    for predicate, kind in _FILLED.items():
        if (filler := _single(objects.get(predicate))) is not None:
            return ClassExpression(
                kind, on_property=on_property, operands=(_expression(filler, index, seen),)
            )
    for predicate, kind in _COUNTED.items():
        count = _single(objects.get(predicate))
        if count is None:
            continue
        if not isinstance(count, Literal) or not count.lexical_form.isdigit():
            return _UNREADABLE
        qualifier = next(
            (q for p in _QUALIFIERS if (q := _single(objects.get(p))) is not None), None
        )
        return ClassExpression(
            kind,
            on_property=on_property,
            cardinality=int(count.lexical_form),
            operands=() if qualifier is None else (_expression(qualifier, index, seen),),
        )
    return _UNREADABLE


def _single(values: list[Term] | None) -> Term | None:
    return values[0] if values is not None and len(values) == 1 else None


def list_items(head: Term, index: BlankIndex) -> Iterator[Term]:
    """The items of the RDF list starting at `head`, in order; a cycle ends it."""
    seen: set[Term] = set()
    node = head
    while isinstance(node, BlankNode) and node not in seen:
        seen.add(node)
        rest: Term = RDF_NIL
        for triple in index.get(node, []):
            if triple.predicate == RDF_FIRST:
                yield triple.object
            elif triple.predicate == RDF_REST:
                rest = triple.object
        node = rest
