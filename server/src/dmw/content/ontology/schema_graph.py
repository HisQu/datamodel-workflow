"""The typed schema graph of one model version: which term relates to which, and how
(content D-15). Pure.

One owner of ontology navigation: slices widened by depth or by named relations, paths between
terms, and the ontology slice for an entry (D-19) all walk this graph. It is built
once per model version from the model's triples and kept with the parsed modules.

An edge is directed as the axiom reads: a class is `subclass_of` its parent, a property has a
`domain` and a `range`, a class `restricts` a property to a filler (`owl:Restriction` under
`rdfs:subClassOf` or `owl:equivalentClass`), an individual is an `instance_of` its classes.
Class expressions (`owl:unionOf`, `owl:intersectionOf`) in a domain, range or filler are read
to their named members, so a property whose domain is "A or B" is a property of A and of B.
`owl:Thing` and the top properties are never an edge's end: everything would meet there.
"""

from __future__ import annotations

import heapq
import itertools
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.terms import (
    OWL_NAMESPACE,
    RDF_FIRST,
    RDF_NIL,
    RDF_REST,
    RDF_TYPE,
    RDFS_NAMESPACE,
    BlankNode,
    Iri,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.rdf.terms import RdfTriple, Subject, Term


class Relation(StrEnum):
    SUBCLASS_OF = "subclass_of"
    SUBPROPERTY_OF = "subproperty_of"
    DOMAIN = "domain"
    """Property → a class of its domain."""
    RANGE = "range"
    """Property → a class or datatype of its range."""
    RESTRICTS = "restricts"
    """Class → a property one of its restrictions is on."""
    RESTRICTS_TO = "restricts_to"
    """Class → a filler of one of its restrictions (`edge.via` names the property)."""
    INSTANCE_OF = "instance_of"
    INVERSE_OF = "inverse_of"
    EQUIVALENT_TO = "equivalent_to"


class Direction(StrEnum):
    OUTGOING = "outgoing"
    INCOMING = "incoming"
    BOTH = "both"


PARENT_RELATIONS: Final = frozenset({Relation.SUBCLASS_OF, Relation.SUBPROPERTY_OF})

_RDFS: Final = RDFS_NAMESPACE
_OWL: Final = OWL_NAMESPACE
_TOP: Final = frozenset(
    {
        f"{_OWL}Thing",
        f"{_OWL}topObjectProperty",
        f"{_OWL}topDataProperty",
        f"{_RDFS}Resource",
    }
)
_DIRECT: Final = {
    Iri(f"{_RDFS}subClassOf"): Relation.SUBCLASS_OF,
    Iri(f"{_RDFS}subPropertyOf"): Relation.SUBPROPERTY_OF,
    Iri(f"{_RDFS}domain"): Relation.DOMAIN,
    Iri(f"{_RDFS}range"): Relation.RANGE,
    Iri(f"{_OWL}inverseOf"): Relation.INVERSE_OF,
    Iri(f"{_OWL}equivalentClass"): Relation.EQUIVALENT_TO,
    Iri(f"{_OWL}equivalentProperty"): Relation.EQUIVALENT_TO,
}
_CLASS_AXIOMS: Final = frozenset({Iri(f"{_RDFS}subClassOf"), Iri(f"{_OWL}equivalentClass")})
_EXPRESSION_LISTS: Final = (Iri(f"{_OWL}unionOf"), Iri(f"{_OWL}intersectionOf"))
_ON_PROPERTY: Final = Iri(f"{_OWL}onProperty")
_FILLERS: Final = (
    Iri(f"{_OWL}someValuesFrom"),
    Iri(f"{_OWL}allValuesFrom"),
    Iri(f"{_OWL}onClass"),
    Iri(f"{_OWL}hasValue"),
)
_RESTRICTION: Final = Iri(f"{_OWL}Restriction")


@dataclass(frozen=True, slots=True, order=True)
class Edge:
    source: str
    relation: Relation
    target: str
    via: str | None = None
    """For `restricts_to`: the restricted property."""

    def other(self, iri: str) -> str:
        return self.target if iri == self.source else self.source


@dataclass(frozen=True, slots=True)
class SchemaGraph:
    terms: Mapping[str, OntologyTerm]
    outgoing: Mapping[str, tuple[Edge, ...]]
    incoming: Mapping[str, tuple[Edge, ...]]

    def edges(
        self,
        iri: str,
        *,
        relations: frozenset[Relation] | None = None,
        direction: Direction = Direction.BOTH,
    ) -> Iterator[Edge]:
        """The edges at one term, outgoing before incoming, each in a fixed order."""
        groups: list[tuple[Edge, ...]] = []
        if direction is not Direction.INCOMING:
            groups.append(self.outgoing.get(iri, ()))
        if direction is not Direction.OUTGOING:
            groups.append(self.incoming.get(iri, ()))
        for edge in itertools.chain.from_iterable(groups):
            if relations is None or edge.relation in relations:
                yield edge

    def degree(self, iri: str) -> int:
        return len(self.outgoing.get(iri, ())) + len(self.incoming.get(iri, ()))

    def ancestors(self, iri: str) -> tuple[str, ...]:
        """Every named superclass or superproperty, nearest first."""
        found: dict[str, None] = {}
        queue = deque([iri])
        while queue:
            for edge in self.edges(
                queue.popleft(), relations=PARENT_RELATIONS, direction=Direction.OUTGOING
            ):
                if edge.target not in found and edge.target != iri:
                    found[edge.target] = None
                    queue.append(edge.target)
        return tuple(found)

    def shortest_path(
        self, source: str, target: str, *, maximum_length: int, hub_penalty: float
    ) -> tuple[Edge, ...] | None:
        """The cheapest path of at most `maximum_length` edges, either direction. Each step
        costs 1, plus `hub_penalty` times the log-degree of the term it enters, so paths
        through hubs are taken only when nothing narrower connects."""
        if source == target:
            return ()
        best: dict[tuple[str, int], float] = {(source, 0): 0.0}
        frontier: list[tuple[float, int, str, tuple[Edge, ...]]] = [(0.0, 0, source, ())]
        while frontier:
            cost, length, node, path = heapq.heappop(frontier)
            if node == target:
                return path
            if length == maximum_length:
                continue
            for edge in self.edges(node):
                step = edge.other(node)
                if any(step in (e.source, e.target) for e in path):
                    continue
                next_cost = cost + 1.0 + hub_penalty * _log_degree(self.degree(step))
                key = (step, length + 1)
                if next_cost < best.get(key, float("inf")):
                    best[key] = next_cost
                    heapq.heappush(frontier, (next_cost, length + 1, step, (*path, edge)))
        return None


def _log_degree(degree: int) -> float:
    return float(degree.bit_length() - 1) if degree > 1 else 0.0


def schema_graph(model: ModelGraph) -> SchemaGraph:
    by_subject: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in model.triples:
        by_subject[triple.subject].append(triple)
    edges: set[Edge] = set()
    for triple in model.triples:
        if not isinstance(triple.subject, Iri):
            continue
        source = triple.subject.value
        relation = _DIRECT.get(triple.predicate)
        if relation is not None:
            for target in _members(triple.object, by_subject):
                edges.add(Edge(source, relation, target))
        if triple.predicate in _CLASS_AXIOMS and isinstance(triple.object, BlankNode):
            edges.update(_restriction_edges(source, triple.object, by_subject))
        if (
            triple.predicate == RDF_TYPE
            and isinstance(triple.object, Iri)
            and triple.object.value in model.terms
            and source in model.terms
        ):
            edges.add(Edge(source, Relation.INSTANCE_OF, triple.object.value))
    kept = sorted(
        edge
        for edge in edges
        if edge.source != edge.target and edge.source not in _TOP and edge.target not in _TOP
    )
    outgoing: defaultdict[str, list[Edge]] = defaultdict(list)
    incoming: defaultdict[str, list[Edge]] = defaultdict(list)
    for edge in kept:
        outgoing[edge.source].append(edge)
        incoming[edge.target].append(edge)
    return SchemaGraph(
        terms=model.terms,
        outgoing={iri: tuple(found) for iri, found in outgoing.items()},
        incoming={iri: tuple(found) for iri, found in incoming.items()},
    )


def _restriction_edges(
    source: str, node: BlankNode, by_subject: Mapping[Subject, list[RdfTriple]]
) -> Iterable[Edge]:
    objects = by_subject.get(node, [])
    if not any(t.predicate == RDF_TYPE and t.object == _RESTRICTION for t in objects):
        # An anonymous class expression (an intersection of restrictions, say): look inside.
        for triple in objects:
            if triple.predicate in _EXPRESSION_LISTS:
                for item in list_items(triple.object, by_subject):
                    if isinstance(item, BlankNode):
                        yield from _restriction_edges(source, item, by_subject)
        return
    properties = [
        t.object.value for t in objects if t.predicate == _ON_PROPERTY and isinstance(t.object, Iri)
    ]
    fillers = [
        member
        for t in objects
        if t.predicate in _FILLERS
        for member in _members(t.object, by_subject)
    ]
    for prop in properties:
        yield Edge(source, Relation.RESTRICTS, prop)
        for filler in fillers:
            yield Edge(source, Relation.RESTRICTS_TO, filler, via=prop)


def _members(term: Term, by_subject: Mapping[Subject, list[RdfTriple]]) -> tuple[str, ...]:
    """The named classes a class expression names: itself, or the members of its union or
    intersection, recursively."""
    if isinstance(term, Iri):
        return (term.value,)
    if not isinstance(term, BlankNode):
        return ()
    found: list[str] = []
    for triple in by_subject.get(term, []):
        if triple.predicate in _EXPRESSION_LISTS:
            for item in list_items(triple.object, by_subject):
                found.extend(_members(item, by_subject))
    return tuple(dict.fromkeys(found))


def list_items(head: Term, by_subject: Mapping[Subject, list[RdfTriple]]) -> Iterator[Term]:
    """The items of the RDF list starting at `head`, in order; a cycle ends it."""
    seen: set[Term] = set()
    node = head
    while isinstance(node, BlankNode) and node not in seen:
        seen.add(node)
        rest: Term = RDF_NIL
        for triple in by_subject.get(node, []):
            if triple.predicate == RDF_FIRST:
                yield triple.object
            elif triple.predicate == RDF_REST:
                rest = triple.object
        node = rest
