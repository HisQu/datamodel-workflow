"""Canonical RDF graphs: blank nodes labelled by what they are, not how they were written
(content spec D-9).

Triples that share blank nodes form a *blank-node component*, such as one OWL restriction
or one list. Each component is canonicalised on its own with RDFC-1.0, and its labels are
derived from the SHA-256 of its canonical N-Triples. So a component's labels depend on that
component only: equal components get equal triples in any graph, and editing one
restriction never relabels another. That makes the diff of two canonical graphs a plain
set difference (`triple_diff.py`). Identical components in one graph are told apart by an
occurrence number; being identical, which one gets which number does not matter.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.terms import BlankNode, RdfTriple, n_triples_line, triple_sort_key

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content.rdf.ports import RdfSyntax

_COMPONENT_KEY_HEXADECIMAL_DIGITS: Final = 32
"""128 bits of SHA-256: no two different components of one graph share a key in practice."""


@dataclass(frozen=True, slots=True)
class CanonicalGraph:
    """A graph whose blank-node labels depend only on the content of their components."""

    triples: frozenset[RdfTriple]

    def sorted_triples(self) -> list[RdfTriple]:
        return sorted(self.triples, key=triple_sort_key)


def canonical_graph(triples: Iterable[RdfTriple], syntax: RdfSyntax) -> CanonicalGraph:
    ground: set[RdfTriple] = set()
    with_blank_nodes: list[RdfTriple] = []
    for triple in triples:
        if triple.blank_nodes():
            with_blank_nodes.append(triple)
        else:
            ground.add(triple)
    canonical = set(ground)
    occurrences: defaultdict[str, int] = defaultdict(int)
    for component_key, component in sorted(
        _canonical_components(with_blank_nodes, syntax), key=lambda keyed: keyed[0]
    ):
        occurrences[component_key] += 1
        prefix = f"b{component_key}o{occurrences[component_key]}"
        canonical.update(_relabelled(triple, prefix) for triple in component)
    return CanonicalGraph(frozenset(canonical))


def _canonical_components(
    triples: Sequence[RdfTriple], syntax: RdfSyntax
) -> list[tuple[str, tuple[RdfTriple, ...]]]:
    keyed_components: list[tuple[str, tuple[RdfTriple, ...]]] = []
    for component in _blank_node_components(triples):
        canonical_triples = syntax.canonicalise_blank_nodes(component)
        lines = sorted(n_triples_line(triple) for triple in canonical_triples)
        key = hashlib.sha256("\n".join(lines).encode()).hexdigest()
        keyed_components.append((key[:_COMPONENT_KEY_HEXADECIMAL_DIGITS], canonical_triples))
    return keyed_components


def _blank_node_components(triples: Sequence[RdfTriple]) -> list[list[RdfTriple]]:
    """Group triples that are connected through shared blank nodes (union-find)."""
    parents: dict[BlankNode, BlankNode] = {}

    def root(node: BlankNode) -> BlankNode:
        parents.setdefault(node, node)
        while parents[node] != node:
            parents[node] = parents[parents[node]]
            node = parents[node]
        return node

    for triple in triples:
        first, *others = triple.blank_nodes()
        for other in others:
            parents[root(other)] = root(first)
    components: defaultdict[BlankNode, list[RdfTriple]] = defaultdict(list)
    for triple in triples:
        components[root(triple.blank_nodes()[0])].append(triple)
    return list(components.values())


def _relabelled(triple: RdfTriple, prefix: str) -> RdfTriple:
    subject = triple.subject
    object_ = triple.object
    return RdfTriple(
        subject=BlankNode(f"{prefix}{subject.label}")
        if isinstance(subject, BlankNode)
        else subject,
        predicate=triple.predicate,
        object=BlankNode(f"{prefix}{object_.label}") if isinstance(object_, BlankNode) else object_,
    )
