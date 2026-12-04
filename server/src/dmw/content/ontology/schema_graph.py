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

from dmw.content.ontology.class_expressions import (
    CLASS_AXIOMS,
    ClassAxiom,
    ExpressionKind,
    blank_index,
    expression,
)
from dmw.content.rdf.terms import OWL_NAMESPACE, RDF_TYPE, RDFS_NAMESPACE, BlankNode, Iri

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from dmw.content.ontology.class_expressions import ClassExpression
    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm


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
_LISTED: Final = frozenset({ExpressionKind.AND, ExpressionKind.OR})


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
    index = blank_index(model.triples)
    edges: set[Edge] = set()
    for triple in model.triples:
        axiom = CLASS_AXIOMS.get(triple.predicate)
        # An equivalence written from the expression's end defines the class all the same.
        if (
            axiom is ClassAxiom.EQUIVALENT_CLASS
            and isinstance(triple.subject, BlankNode)
            and isinstance(triple.object, Iri)
        ):
            edges.update(_restriction_edges(triple.object.value, expression(triple.subject, index)))
        if not isinstance(triple.subject, Iri):
            continue
        source = triple.subject.value
        relation = _DIRECT.get(triple.predicate)
        if relation is not None:
            for target in _members(expression(triple.object, index)):
                edges.add(Edge(source, relation, target))
        if axiom is not None and isinstance(triple.object, BlankNode):
            edges.update(_restriction_edges(source, expression(triple.object, index)))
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


def _restriction_edges(source: str, defined: ClassExpression) -> Iterator[Edge]:
    """A class `restricts` each property a restriction of its definition names, `restricts_to`
    the classes and individuals the filler names; inside an intersection or union, each part."""
    if defined.on_property is not None:
        yield Edge(source, Relation.RESTRICTS, defined.on_property)
        for filler in defined.operands:
            for target in _members(filler):
                yield Edge(source, Relation.RESTRICTS_TO, target, via=defined.on_property)
    elif defined.kind in _LISTED:
        for part in defined.operands:
            yield from _restriction_edges(source, part)


def _members(named: ClassExpression) -> tuple[str, ...]:
    """The named terms a class expression names: itself, or the members of its union or
    intersection, recursively."""
    if named.kind is ExpressionKind.NAMED and named.iri is not None:
        return (named.iri,)
    if named.kind not in _LISTED:
        return ()
    return tuple(dict.fromkeys(iri for part in named.operands for iri in _members(part)))
