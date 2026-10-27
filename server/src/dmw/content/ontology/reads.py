"""Term search and slices over one model version (mcp-endpoint.md, Tools). Pure.

A slice is "this part of the ontology" without the whole model in context (FR-THREAD-9):

- depth 0: the triples whose subject is one of the terms, with the blank-node structures
  they reach (restrictions, lists), so every axiom comes whole;
- depth 1 adds the terms' direct parents and children and the properties with a term as
  domain or range; depth 2 adds one more step.

A walk can name the relations and the direction to follow instead (neighbourhood reads,
content D-15), and can add the shortest paths joining the requested terms. Every walk goes
through the model's schema graph, the one owner of ontology navigation.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.schema_graph import (
    PARENT_RELATIONS,
    Direction,
    Relation,
    schema_graph,
)
from dmw.content.rdf.canonical_graphs import CanonicalGraph
from dmw.content.rdf.terms import BlankNode, Iri, RdfTriple
from dmw.content.rdf.turtle_writer import turtle_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.ontology.schema_graph import Edge, SchemaGraph
    from dmw.content.process.selectors import OntologyTermKind
    from dmw.content.rdf.terms import Subject

_PROPERTY_ENDS: Final = frozenset({Relation.DOMAIN, Relation.RANGE})
CONNECT_PATH_LENGTH: Final = 4
CONNECT_HUB_PENALTY: Final = 0.5
MAXIMUM_CONNECTED_TERMS: Final = 8
"""`connect` joins every pair of at most this many requested terms."""


@dataclass(frozen=True, slots=True)
class SliceWalk:
    """How a slice widens. Without relations: parents and children, and the properties with
    a term as domain or range (the default since M3)."""

    relations: frozenset[Relation] | None = None
    direction: Direction = Direction.BOTH
    connect: bool = False
    """Add the shortest paths (at most `CONNECT_PATH_LENGTH` edges) joining the requested
    terms, through narrow terms first."""


@dataclass(frozen=True, slots=True)
class SliceContent:
    requested_iris: tuple[str, ...]
    included_iris: tuple[str, ...]
    """The requested terms and their neighbours up to the depth, sorted."""
    missing_iris: tuple[str, ...]
    """Requested IRIs that are the subject of no triple in the model version."""
    triple_count: int
    turtle: str
    terms: tuple[OntologyTerm, ...]
    """Term cards of the included IRIs that are declared terms."""
    edges: tuple[Edge, ...] = ()
    """The schema graph's edges among the included IRIs."""
    paths: tuple[tuple[Edge, ...], ...] = field(default=())
    """With `connect`: the paths joining the requested terms."""


def matching_terms(
    model: ModelGraph,
    query: str,
    *,
    term_kinds: frozenset[OntologyTermKind] | None,
    limit: int,
) -> list[OntologyTerm]:
    """Terms whose label or IRI contains `query`, ignoring case: exact label matches
    first, then labels starting with it, then other label matches, then IRI matches."""
    needle = query.casefold()
    ranked: list[tuple[int, str, OntologyTerm]] = []
    for term in model.terms.values():
        if term_kinds is not None and term.kind not in term_kinds:
            continue
        labels = [label.text.casefold() for label in term.labels]
        if needle in labels:
            rank = 0
        elif any(label.startswith(needle) for label in labels):
            rank = 1
        elif any(needle in label for label in labels):
            rank = 2
        elif needle in term.iri.casefold():
            rank = 3
        else:
            continue
        ranked.append((rank, labels[0] if labels else term.iri.casefold(), term))
    ranked.sort(key=lambda entry: (entry[0], entry[1], entry[2].iri))
    return [term for _, _, term in ranked[:limit]]


def ontology_slice(
    model: ModelGraph,
    iris: Sequence[str],
    *,
    depth: int,
    graph: SchemaGraph | None = None,
    walk: SliceWalk | None = None,
) -> SliceContent:
    schema = graph if graph is not None else schema_graph(model)
    how = walk if walk is not None else SliceWalk()
    by_subject: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in model.triples:
        by_subject[triple.subject].append(triple)
    included = dict.fromkeys(iris)
    frontier = set(included)
    for _ in range(depth):
        frontier = {n for iri in frontier for n in _neighbours(schema, iri, how)} - set(included)
        included.update(dict.fromkeys(sorted(frontier)))
    paths = _connecting(schema, iris) if how.connect else ()
    for path in paths:
        for edge in path:
            included.update(dict.fromkeys((edge.source, edge.target)))
    triples: set[RdfTriple] = set()
    for iri in included:
        triples.update(_with_blank_node_structures(by_subject, Iri(iri)))
    canonical = CanonicalGraph(frozenset(triples))
    included_iris = tuple(sorted(included))
    inside = set(included_iris)
    return SliceContent(
        requested_iris=tuple(iris),
        included_iris=included_iris,
        missing_iris=tuple(sorted({iri for iri in iris if Iri(iri) not in by_subject})),
        triple_count=len(triples),
        turtle=turtle_text(canonical, header_lines=[], prefixes=model.prefixes),
        terms=tuple(model.terms[iri] for iri in included_iris if iri in model.terms),
        edges=tuple(
            edge
            for iri in included_iris
            for edge in schema.outgoing.get(iri, ())
            if edge.target in inside
        ),
        paths=paths,
    )


def _neighbours(graph: SchemaGraph, iri: str, walk: SliceWalk) -> set[str]:
    if walk.relations is not None:
        return {
            e.other(iri)
            for e in graph.edges(iri, relations=walk.relations, direction=walk.direction)
        }
    found = {e.other(iri) for e in graph.edges(iri, relations=PARENT_RELATIONS)}
    found.update(
        e.source for e in graph.edges(iri, relations=_PROPERTY_ENDS, direction=Direction.INCOMING)
    )
    return found


def _connecting(graph: SchemaGraph, iris: Sequence[str]) -> tuple[tuple[Edge, ...], ...]:
    found: list[tuple[Edge, ...]] = []
    for source, target in itertools.combinations(
        list(dict.fromkeys(iris))[:MAXIMUM_CONNECTED_TERMS], 2
    ):
        path = graph.shortest_path(
            source, target, maximum_length=CONNECT_PATH_LENGTH, hub_penalty=CONNECT_HUB_PENALTY
        )
        if path:
            found.append(path)
    return tuple(found)


def _with_blank_node_structures(
    by_subject: defaultdict[Subject, list[RdfTriple]], subject: Subject
) -> set[RdfTriple]:
    collected: set[RdfTriple] = set()
    pending: list[Subject] = [subject]
    visited: set[Subject] = set()
    while pending:
        current = pending.pop()
        if current in visited:
            continue
        visited.add(current)
        for triple in by_subject.get(current, []):
            collected.add(triple)
            if isinstance(triple.object, BlankNode):
                pending.append(triple.object)
    return collected
