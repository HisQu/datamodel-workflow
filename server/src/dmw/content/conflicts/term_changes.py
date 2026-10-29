"""How each changed term of a model changed between two versions (reviews.md R-5). Pure.

The model diff is the set difference of both models' triples (all ontology modules), so a
triple that only moved from one module to another is no change. Every domain term of a
changed triple (not RDF, RDFS, OWL, XSD, SHACL or SKOS) is a changed term: a new
`skos:definition` changes the term it annotates. A term declared only at the base
is `removed` (or `renamed`, if a term declared only at the head shares a label with it); one
declared only at the head, or not named by any triple of the base (an ontology's own IRI in
a first model), is `added`. Any other term gets one kind per aspect its changed triples
touch. Triples that share blank nodes are one axiom (a restriction, a list): every
term in a changed axiom has its signature changed.
"""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING, Final

from dmw.content.conflicts.model import TermChange, TermChangeKind
from dmw.content.ontology.model_graph import (
    PARENT_PREDICATES,
    RDFS_COMMENT,
    RDFS_DOMAIN,
    RDFS_LABEL,
    RDFS_RANGE,
)
from dmw.content.rdf.terms import OWL_NAMESPACE, RDF_TYPE, SKOS_NAMESPACE, BlankNode, Iri

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.ontology.model_graph import ModelGraph, TermLabel
    from dmw.content.rdf.terms import RdfTriple

_SIGNATURE_PREDICATES: Final = frozenset(
    {
        RDF_TYPE,
        RDFS_DOMAIN,
        RDFS_RANGE,
        Iri(f"{OWL_NAMESPACE}inverseOf"),
        Iri(f"{OWL_NAMESPACE}propertyChainAxiom"),
        Iri(f"{OWL_NAMESPACE}equivalentProperty"),
        Iri(f"{OWL_NAMESPACE}disjointWith"),
    }
)
_HIERARCHY_PREDICATES: Final = PARENT_PREDICATES | {Iri(f"{OWL_NAMESPACE}equivalentClass")}
_LABEL_PREDICATES: Final = frozenset(
    {RDFS_LABEL, Iri(f"{SKOS_NAMESPACE}prefLabel"), Iri(f"{SKOS_NAMESPACE}altLabel")}
)
_DEFINITION_PREDICATES: Final = frozenset(
    {
        Iri(f"{SKOS_NAMESPACE}definition"),
        Iri("http://purl.obolibrary.org/obo/IAO_0000115"),
        RDFS_COMMENT,
    }
)
_KIND_ORDER: Final = tuple(TermChangeKind)


def term_changes(base: ModelGraph, head: ModelGraph) -> tuple[TermChange, ...]:
    """Every changed term, by IRI."""
    changed = (base.triples - head.triples) | (head.triples - base.triples)
    aspects = _aspects_by_term(changed)
    head_only = [iri for iri in head.terms if iri not in base.terms]
    named_at_base = _named_iris(base.triples)
    changes: list[TermChange] = []
    for iri in sorted(aspects):
        in_base = iri in base.terms
        in_head = iri in head.terms
        if in_base and not in_head:
            labels = _labels(base, iri)
            renamed_to = _renamed_to(labels, head, head_only)
            kinds: tuple[TermChangeKind, ...] = (
                (TermChangeKind.REMOVED, TermChangeKind.RENAMED)
                if renamed_to is not None
                else (TermChangeKind.REMOVED,)
            )
            changes.append(TermChange(iri=iri, kinds=kinds, labels=labels, renamed_to=renamed_to))
        elif (in_head and not in_base) or iri not in named_at_base:
            changes.append(
                TermChange(
                    iri=iri,
                    kinds=(TermChangeKind.ADDED,),
                    labels=_labels(head, iri),
                    renamed_to=None,
                )
            )
        else:
            changes.append(
                TermChange(
                    iri=iri,
                    kinds=tuple(kind for kind in _KIND_ORDER if kind in aspects[iri]),
                    labels=_labels(head, iri),
                    renamed_to=None,
                )
            )
    return tuple(changes)


def _aspects_by_term(changed: Iterable[RdfTriple]) -> dict[str, set[TermChangeKind]]:
    aspects: defaultdict[str, set[TermChangeKind]] = defaultdict(set)
    ground: list[RdfTriple] = []
    axioms: list[RdfTriple] = []
    for triple in changed:
        (axioms if triple.blank_nodes() else ground).append(triple)
    for triple in ground:
        for iri, kind in _ground_aspects(triple):
            aspects[iri].add(kind)
    for component in _blank_node_components(axioms):
        for iri in _domain_iris(component):
            aspects[iri].add(TermChangeKind.SIGNATURE_CHANGED)
    return dict(aspects)


def _ground_aspects(triple: RdfTriple) -> list[tuple[str, TermChangeKind]]:
    """The aspect a triple without blank nodes changes, for each domain term in it."""
    predicate = triple.predicate
    aspects: list[tuple[str, TermChangeKind]] = []
    if isinstance(triple.subject, Iri) and triple.subject.is_domain_term():
        aspects.append((triple.subject.value, _subject_aspect(predicate)))
    if isinstance(triple.object, Iri) and triple.object.is_domain_term():
        object_aspect = (
            TermChangeKind.HIERARCHY_CHANGED
            if predicate in _HIERARCHY_PREDICATES
            else TermChangeKind.OTHER_CHANGED
        )
        aspects.append((triple.object.value, object_aspect))
    if predicate.is_domain_term():
        aspects.append((predicate.value, TermChangeKind.OTHER_CHANGED))
    return aspects


def _subject_aspect(predicate: Iri) -> TermChangeKind:
    if predicate in _SIGNATURE_PREDICATES:
        return TermChangeKind.SIGNATURE_CHANGED
    if predicate in _HIERARCHY_PREDICATES:
        return TermChangeKind.HIERARCHY_CHANGED
    if predicate in _LABEL_PREDICATES:
        return TermChangeKind.LABEL_CHANGED
    if predicate in _DEFINITION_PREDICATES:
        return TermChangeKind.DEFINITION_CHANGED
    return TermChangeKind.OTHER_CHANGED


def _blank_node_components(triples: list[RdfTriple]) -> list[list[RdfTriple]]:
    """Triples grouped by the blank nodes they share (one axiom each)."""
    parent: dict[BlankNode, BlankNode] = {}

    def root(node: BlankNode) -> BlankNode:
        while parent.setdefault(node, node) != node:
            node = parent[node]
        return node

    for triple in triples:
        first, *others = triple.blank_nodes()
        for other in others:
            parent[root(other)] = root(first)
    components: defaultdict[BlankNode, list[RdfTriple]] = defaultdict(list)
    for triple in triples:
        components[root(triple.blank_nodes()[0])].append(triple)
    return list(components.values())


def _named_iris(triples: Iterable[RdfTriple]) -> set[str]:
    return {
        term.value
        for triple in triples
        for term in (triple.subject, triple.predicate, triple.object)
        if isinstance(term, Iri)
    }


def _domain_iris(triples: Iterable[RdfTriple]) -> set[str]:
    return {
        term.value
        for triple in triples
        for term in (triple.subject, triple.predicate, triple.object)
        if isinstance(term, Iri) and term.is_domain_term()
    }


def _labels(model: ModelGraph, iri: str) -> tuple[TermLabel, ...]:
    term = model.terms.get(iri)
    return term.labels if term is not None else ()


def _renamed_to(
    labels: tuple[TermLabel, ...], head: ModelGraph, head_only: list[str]
) -> str | None:
    """A term new at the head with one of these labels (ignoring case and language), if any."""
    wanted = {label.text.casefold() for label in labels}
    if not wanted:
        return None
    for iri in head_only:
        if wanted & {label.text.casefold() for label in _labels(head, iri)}:
            return iri
    return None
