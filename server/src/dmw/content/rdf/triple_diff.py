"""The triple-level diff of two canonical graphs (FR-VERSION-7, content spec D-12). Pure.

Canonical labels depend only on a blank-node component's content (`canonical_graphs.py`),
so equal components give equal triples and the diff is a set difference. A changed
restriction shows as its old component removed and the new one added: one axiom out, one
in. Reformatting or relabelling shows nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.rdf.terms import Iri, triple_sort_key

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.rdf.canonical_graphs import CanonicalGraph
    from dmw.content.rdf.terms import RdfTriple


@dataclass(frozen=True, slots=True)
class TripleDiff:
    """Sorted added and removed triples, and the domain terms they touch."""

    added_triples: tuple[RdfTriple, ...]
    removed_triples: tuple[RdfTriple, ...]
    touched_terms: tuple[Iri, ...]
    """Every IRI in an added or removed triple, except the W3C vocabularies' own terms."""

    @property
    def is_empty(self) -> bool:
        return not self.added_triples and not self.removed_triples


def diff_graphs(old: CanonicalGraph, new: CanonicalGraph) -> TripleDiff:
    added = sorted(new.triples - old.triples, key=triple_sort_key)
    removed = sorted(old.triples - new.triples, key=triple_sort_key)
    return TripleDiff(
        added_triples=tuple(added),
        removed_triples=tuple(removed),
        touched_terms=_touched_terms([*added, *removed]),
    )


def _touched_terms(triples: Iterable[RdfTriple]) -> tuple[Iri, ...]:
    terms = {
        term
        for triple in triples
        for term in (triple.subject, triple.predicate, triple.object)
        if isinstance(term, Iri) and not term.is_w3c_vocabulary_term()
    }
    return tuple(sorted(terms, key=lambda iri: iri.value))
