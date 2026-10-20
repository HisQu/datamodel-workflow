"""RDF statements for resolving candidates: ground triples, and blank-node structures as one
statement each (a restriction, a list), as content D-9 matches them. Pure."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.rdf.terms import BlankNode, Iri, RdfTriple

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.rdf.terms import Term


@dataclass(frozen=True, slots=True)
class Statement:
    triples: tuple[RdfTriple, ...]

    @property
    def subjects(self) -> frozenset[str]:
        """The IRI subjects: the terms the statement is about."""
        return frozenset(
            triple.subject.value for triple in self.triples if isinstance(triple.subject, Iri)
        )

    def predicate_about(self, iri: str) -> Iri | None:
        """The predicate of the statement's triple about `iri`, if it is about `iri`."""
        for triple in self.triples:
            if isinstance(triple.subject, Iri) and triple.subject.value == iri:
                return triple.predicate
        return None

    def mention_count(self, iri: str) -> int:
        return sum(
            isinstance(term, Iri) and term.value == iri
            for triple in self.triples
            for term in (triple.subject, triple.predicate, triple.object)
        )

    def mentions(self, iri: str) -> bool:
        return self.mention_count(iri) > 0

    def rewritten(self, old: str, new: str) -> tuple[Statement, int]:
        """The statement with `old` written as `new` everywhere, and how often."""
        count = 0
        triples: list[RdfTriple] = []
        for triple in self.triples:
            terms: list[Term] = []
            for term in (triple.subject, triple.predicate, triple.object):
                if isinstance(term, Iri) and term.value == old:
                    count += 1
                    terms.append(Iri(new))
                else:
                    terms.append(term)
            subject, predicate, object_ = terms
            assert isinstance(subject, Iri | BlankNode)  # noqa: S101 - an IRI stays an IRI
            assert isinstance(predicate, Iri)  # noqa: S101
            triples.append(RdfTriple(subject, predicate, object_))
        return Statement(tuple(triples)), count

    def with_predicate(self, about: str, predicate: Iri) -> Statement:
        """The statement with its triple about `about` given another predicate."""
        return Statement(
            tuple(
                RdfTriple(triple.subject, predicate, triple.object)
                if isinstance(triple.subject, Iri) and triple.subject.value == about
                else triple
                for triple in self.triples
            )
        )


def statements(triples: Iterable[RdfTriple]) -> list[Statement]:
    """Ground triples one by one, and triples that share blank nodes together."""
    parent: dict[BlankNode, BlankNode] = {}

    def root(node: BlankNode) -> BlankNode:
        while parent.setdefault(node, node) != node:
            node = parent[node]
        return node

    ground: list[Statement] = []
    with_blank_nodes: list[RdfTriple] = []
    for triple in triples:
        nodes = triple.blank_nodes()
        if not nodes:
            ground.append(Statement((triple,)))
            continue
        with_blank_nodes.append(triple)
        first, *others = nodes
        for other in others:
            parent[root(other)] = root(first)
    components: defaultdict[BlankNode, list[RdfTriple]] = defaultdict(list)
    for triple in with_blank_nodes:
        components[root(triple.blank_nodes()[0])].append(triple)
    return ground + [Statement(tuple(component)) for component in components.values()]


def triples_of(parts: Iterable[Statement]) -> frozenset[RdfTriple]:
    return frozenset(triple for part in parts for triple in part.triples)
