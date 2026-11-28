"""How each changed term of a model changed between two versions (reviews.md R-5). Pure.

The model diff is the set difference of both models' triples (all ontology modules), so a
triple that only moved from one module to another is no change. A changed triple changes the
domain term (not RDF, RDFS, OWL, XSD, SHACL or SKOS) it is about, its subject: a new
`skos:definition` changes the term it annotates, and a new subclass changes the subclass,
not its parent. A term that a changed triple only names, as another term's parent, domain,
range, type or annotation value, or as its predicate, is not changed by it (#250). Symmetric
statements (`owl:equivalentClass`, `owl:disjointWith`, `owl:inverseOf`, ...) change both
ends. Triples that share blank nodes are one axiom (a restriction, a list): it changes the
signature of the named terms it hangs from, or of every term in it when it hangs from none
(`owl:AllDisjointClasses`).

A property's domain and range are compared by what they admit. Each `rdfs:domain` (or
`rdfs:range`) statement admits a named class or the named classes of a union; several
statements must all hold; any other class expression is equal only to itself. A head that
admits everything the base admitted (a wider union, a superclass at the head, a statement
dropped) leaves the property unchanged; any other change changes its signature.

A term declared only at the base is `removed` (or `renamed`, if a term declared only at the
head shares a label with it); one declared only at the head, or not named by any triple of
the base (an ontology's own IRI in a first model), is `added`. Any other term gets one kind
per aspect its changed triples touch.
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
    RDFS_SUBCLASS_OF,
)
from dmw.content.ontology.schema_graph import list_items
from dmw.content.rdf.terms import (
    OWL_NAMESPACE,
    RDF_TYPE,
    RDFS_NAMESPACE,
    SKOS_NAMESPACE,
    BlankNode,
    Iri,
    Literal,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.ontology.model_graph import ModelGraph, TermLabel
    from dmw.content.rdf.terms import RdfTriple, Subject, Term

_SIGNATURE_PREDICATES: Final = frozenset(
    {
        RDF_TYPE,
        RDFS_DOMAIN,
        RDFS_RANGE,
        Iri(f"{OWL_NAMESPACE}inverseOf"),
        Iri(f"{OWL_NAMESPACE}propertyChainAxiom"),
        Iri(f"{OWL_NAMESPACE}equivalentProperty"),
        Iri(f"{OWL_NAMESPACE}disjointWith"),
        Iri(f"{OWL_NAMESPACE}propertyDisjointWith"),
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
_SYMMETRIC_PREDICATES: Final = frozenset(
    {
        Iri(f"{OWL_NAMESPACE}{name}")
        for name in (
            "equivalentClass",
            "equivalentProperty",
            "disjointWith",
            "propertyDisjointWith",
            "inverseOf",
            "sameAs",
        )
    }
)
_N_ARY_AXIOMS: Final = frozenset(
    {
        Iri(f"{OWL_NAMESPACE}{name}")
        for name in ("AllDisjointClasses", "AllDisjointProperties", "AllDifferent")
    }
)
"""Axioms about all their members alike."""
_ANNOTATED_SOURCE: Final = Iri(f"{OWL_NAMESPACE}annotatedSource")
_BOUND_PREDICATES: Final = frozenset({RDFS_DOMAIN, RDFS_RANGE})
_UNION_OF: Final = Iri(f"{OWL_NAMESPACE}unionOf")
_OWL_CLASS: Final = Iri(f"{OWL_NAMESPACE}Class")
_ADMITS_EVERYTHING: Final = frozenset({f"{OWL_NAMESPACE}Thing", f"{RDFS_NAMESPACE}Resource"})
_KIND_ORDER: Final = tuple(TermChangeKind)

type _Bound = frozenset[str] | BlankNode | Literal
"""What one domain or range statement admits: the named classes of a union (one, for a named
class), or a class expression equal only to itself (its canonical blank node)."""
type _Bounds = Mapping[tuple[str, Iri], frozenset[_Bound]]
"""Per property and `rdfs:domain` or `rdfs:range`, its statements, which all hold."""


def term_changes(base: ModelGraph, head: ModelGraph) -> tuple[TermChange, ...]:
    """Every changed term, by IRI."""
    changed = (base.triples - head.triples) | (head.triples - base.triples)
    aspects = _aspects_by_term(changed)
    for iri in _narrowed_bounds(base, head):
        aspects.setdefault(iri, set()).add(TermChangeKind.SIGNATURE_CHANGED)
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
        if triple.predicate in _BOUND_PREDICATES:
            continue  # compared by what they admit: `_narrowed_bounds`
        aspect = _subject_aspect(triple.predicate)
        for iri in _changed_ends(triple):
            aspects[iri].add(aspect)
    for component in _blank_node_components(axioms):
        for iri in _axiom_owners(component):
            aspects[iri].add(TermChangeKind.SIGNATURE_CHANGED)
    return dict(aspects)


def _changed_ends(triple: RdfTriple) -> list[str]:
    """The domain terms a triple is about: its subject, and its object if it is symmetric."""
    ends = (
        (triple.subject, triple.object)
        if triple.predicate in _SYMMETRIC_PREDICATES
        else (triple.subject,)
    )
    return [end.value for end in ends if isinstance(end, Iri) and end.is_domain_term()]


def _axiom_owners(component: list[RdfTriple]) -> set[str]:
    """The terms an axiom is about: every member of an n-ary axiom (`owl:AllDisjointClasses`),
    the annotated statement's subject for an `owl:Axiom` annotation, else the ends of its
    statements (a domain or range is left to `_narrowed_bounds`); every domain term in it if
    it hangs from no named term."""
    if any(t.predicate == RDF_TYPE and t.object in _N_ARY_AXIOMS for t in component):
        return _domain_iris(component)
    sources = {
        t.object.value
        for t in component
        if t.predicate == _ANNOTATED_SOURCE and isinstance(t.object, Iri)
    }
    if sources:
        return {iri for iri in sources if Iri(iri).is_domain_term()}
    owners = {
        iri
        for triple in component
        if triple.predicate not in _BOUND_PREDICATES
        for iri in _changed_ends(triple)
    }
    named = any(isinstance(triple.subject, Iri) for triple in component)
    return owners if owners or named else _domain_iris(component)


def _narrowed_bounds(base: ModelGraph, head: ModelGraph) -> set[str]:
    """The properties whose head domain or range admits less than at the base, judged by the
    head's named `rdfs:subClassOf` statements. A property need not be declared in the
    compared models: a module may bound a property another module declares."""
    at_base = _bounds(base.triples)
    at_head = _bounds(head.triples)
    parents = _class_parents(head.triples)
    return {
        key[0]
        for key in at_base.keys() | at_head.keys()
        if not _admits_all(at_base.get(key, frozenset()), at_head.get(key, frozenset()), parents)
    }


def _class_parents(triples: frozenset[RdfTriple]) -> Mapping[str, frozenset[str]]:
    parents: defaultdict[str, set[str]] = defaultdict(set)
    for triple in triples:
        subject, parent = triple.subject, triple.object
        if (
            triple.predicate == RDFS_SUBCLASS_OF
            and isinstance(subject, Iri)
            and isinstance(parent, Iri)
        ):
            parents[subject.value].add(parent.value)
    return {iri: frozenset(found) for iri, found in parents.items()}


def _bounds(triples: frozenset[RdfTriple]) -> _Bounds:
    by_subject: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in triples:
        by_subject[triple.subject].append(triple)
    bounds: defaultdict[tuple[str, Iri], set[_Bound]] = defaultdict(set)
    for triple in triples:
        subject = triple.subject
        if (
            triple.predicate in _BOUND_PREDICATES
            and isinstance(subject, Iri)
            and subject.is_domain_term()
        ):
            bounds[subject.value, triple.predicate].add(_bound(triple.object, by_subject))
    return {key: frozenset(found) for key, found in bounds.items()}


def _bound(term: Term, by_subject: Mapping[Subject, list[RdfTriple]]) -> _Bound:
    if isinstance(term, Iri):
        return frozenset({term.value})
    if isinstance(term, BlankNode):
        statements = [
            triple
            for triple in by_subject.get(term, [])
            if not (triple.predicate == RDF_TYPE and triple.object == _OWL_CLASS)
        ]
        if len(statements) == 1 and statements[0].predicate == _UNION_OF:
            members = list(list_items(statements[0].object, by_subject))
            if members and all(isinstance(member, Iri) for member in members):
                return frozenset(member.value for member in members if isinstance(member, Iri))
    return term


def _admits_all(
    base: frozenset[_Bound], head: frozenset[_Bound], parents: Mapping[str, frozenset[str]]
) -> bool:
    """Whether every head statement holds wherever the base's statements all hold: each
    admits everything, or is implied by one of them."""
    return all(
        (isinstance(wide, frozenset) and wide & _ADMITS_EVERYTHING)
        or any(_within(narrow, wide, parents) for narrow in base)
        for wide in head
    )


def _within(narrow: _Bound, wide: _Bound, parents: Mapping[str, frozenset[str]]) -> bool:
    if not isinstance(narrow, frozenset) or not isinstance(wide, frozenset):
        return narrow == wide
    return all(wide & ({iri} | _ancestors(iri, parents)) for iri in narrow)


def _ancestors(iri: str, parents: Mapping[str, frozenset[str]]) -> set[str]:
    found: set[str] = set()
    pending = [iri]
    while pending:
        for parent in parents.get(pending.pop(), frozenset()):
            if parent not in found:
                found.add(parent)
                pending.append(parent)
    return found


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
