"""The domain terms a shapes graph names that the terms gate would refuse in instance data
(I-216, D7): a shape that targets or requires a class or property the bound data model lacks
can never be met by admitted data, however green its own checks are.

Classes (`sh:targetClass`, `sh:class`) must be classes of the model, and the properties of a
path (`sh:path`, with sequence, alternative, inverse and repeated paths) and of
`sh:targetSubjectsOf`, `sh:targetObjectsOf` and the comparison constraints (`sh:equals`,
`sh:disjoint`, `sh:lessThan`, `sh:lessThanOrEquals`) must be properties of it, both read from the
same inventory the terms gate uses (`instance_data.py`). The terms of the W3C vocabularies
are the languages' own and always resolve; individuals and values (`sh:targetNode`,
`sh:hasValue`, `sh:in`) need no declaration. Nothing is fetched: what the model's closure
does not hold, it lacks. A project's document view names its terms by the same rule
(`document_view_admission.py`), through `unresolved_terms`.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.process.selectors import OntologyTermKind
from dmw.content.rdf.terms import RDF_FIRST, RDF_NIL, RDF_REST, SHACL_NAMESPACE, Iri
from dmw.content.services.change_sets.instance_data import ADMITTED_PROPERTY_KINDS

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.rdf.terms import RdfTriple, Term


class ShapeTermRole(StrEnum):
    CLASS = "class"
    PROPERTY = "property"


@dataclass(frozen=True, slots=True)
class UnresolvedShapeTerm:
    """A term a shape or a document view names in `where` (such as `sh:path`) that is no
    `role` of the model."""

    iri: str
    role: ShapeTermRole
    where: str


_CLASS_PREDICATES: Final = ("targetClass", "class")
_PROPERTY_PREDICATES: Final = (
    "targetSubjectsOf",
    "targetObjectsOf",
    "equals",
    "disjoint",
    "lessThan",
    "lessThanOrEquals",
)
_NESTED_PATHS: Final = ("inversePath", "zeroOrMorePath", "oneOrMorePath", "zeroOrOnePath")


def unresolved_shape_terms(
    triples: Iterable[RdfTriple], kinds: Mapping[str, OntologyTermKind]
) -> tuple[UnresolvedShapeTerm, ...]:
    """Each class or property the shapes name that `kinds` (the terms gate's inventory) lacks
    in that role, once, sorted."""
    objects: defaultdict[tuple[Term, str], list[Term]] = defaultdict(list)
    for triple in triples:
        objects[(triple.subject, triple.predicate.value)].append(triple.object)
    found: set[UnresolvedShapeTerm] = set()
    for (_subject, predicate), values in list(objects.items()):
        local = predicate.removeprefix(SHACL_NAMESPACE)
        if predicate == local:
            continue
        for value in values:
            if local in _CLASS_PREDICATES:
                found.update(unresolved_terms((value,), ShapeTermRole.CLASS, f"sh:{local}", kinds))
            elif local in _PROPERTY_PREDICATES:
                found.update(
                    unresolved_terms((value,), ShapeTermRole.PROPERTY, f"sh:{local}", kinds)
                )
            elif local == "path":
                found.update(
                    unresolved_terms(
                        _path_iris(value, objects), ShapeTermRole.PROPERTY, "sh:path", kinds
                    )
                )
    return tuple(sorted(found, key=lambda term: (term.iri, term.role, term.where)))


def unresolved_terms(
    terms: Iterable[Term], role: ShapeTermRole, where: str, kinds: Mapping[str, OntologyTermKind]
) -> Iterable[UnresolvedShapeTerm]:
    """Each of `terms` that `kinds` lacks in `role`; the W3C languages' own terms resolve."""
    for term in terms:
        if not isinstance(term, Iri) or term.is_w3c_vocabulary_term():
            continue
        kind = kinds.get(term.value)
        resolves = (
            kind is OntologyTermKind.CLASS
            if role is ShapeTermRole.CLASS
            else kind in ADMITTED_PROPERTY_KINDS
        )
        if not resolves:
            yield UnresolvedShapeTerm(iri=term.value, role=role, where=where)


def _path_iris(path: Term, objects: Mapping[tuple[Term, str], list[Term]]) -> list[Term]:
    """The properties a SHACL path names, through lists and nested paths; a cycle ends it."""
    found: list[Term] = []
    pending: list[Term] = [path]
    seen: set[Term] = set()
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        seen.add(node)
        if isinstance(node, Iri):
            if node != RDF_NIL:
                found.append(node)
            continue
        pending.extend(objects.get((node, RDF_FIRST.value), ()))
        pending.extend(objects.get((node, RDF_REST.value), ()))
        pending.extend(objects.get((node, f"{SHACL_NAMESPACE}alternativePath"), ()))
        for nested in _NESTED_PATHS:
            pending.extend(objects.get((node, f"{SHACL_NAMESPACE}{nested}"), ()))
    return found
