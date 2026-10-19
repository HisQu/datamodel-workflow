"""Term search and slices over one model version (mcp-endpoint.md, Tools). Pure.

A slice is "this part of the ontology" without the whole model in context (FR-THREAD-9):

- depth 0: the triples whose subject is one of the terms, with the blank-node structures
  they reach (restrictions, lists), so every axiom comes whole;
- depth 1 adds the terms' direct parents and children and the properties with a term as
  domain or range; depth 2 adds one more step.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import PARENT_PREDICATES, RDFS_DOMAIN, RDFS_RANGE
from dmw.content.rdf.canonical_graphs import CanonicalGraph
from dmw.content.rdf.terms import BlankNode, Iri, RdfTriple
from dmw.content.rdf.turtle_writer import turtle_text

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.process.selectors import OntologyTermKind
    from dmw.content.rdf.terms import Subject

_NEIGHBOUR_PREDICATES: Final = frozenset({RDFS_DOMAIN, RDFS_RANGE})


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


def ontology_slice(model: ModelGraph, iris: Sequence[str], *, depth: int) -> SliceContent:
    by_subject: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in model.triples:
        by_subject[triple.subject].append(triple)
    included = {Iri(iri) for iri in iris}
    for _ in range(depth):
        included |= _neighbours(model.triples, included)
    triples: set[RdfTriple] = set()
    for subject in included:
        triples.update(_with_blank_node_structures(by_subject, subject))
    graph = CanonicalGraph(frozenset(triples))
    included_iris = tuple(sorted(iri.value for iri in included))
    return SliceContent(
        requested_iris=tuple(iris),
        included_iris=included_iris,
        missing_iris=tuple(sorted({iri for iri in iris if Iri(iri) not in by_subject})),
        triple_count=len(triples),
        turtle=turtle_text(graph, header_lines=[], prefixes=model.prefixes),
        terms=tuple(model.terms[iri] for iri in included_iris if iri in model.terms),
    )


def _neighbours(triples: Iterable[RdfTriple], terms: set[Iri]) -> set[Iri]:
    found: set[Iri] = set()
    for triple in triples:
        if not isinstance(triple.subject, Iri) or not isinstance(triple.object, Iri):
            continue
        if triple.predicate in PARENT_PREDICATES:
            if triple.subject in terms:
                found.add(triple.object)
            if triple.object in terms:
                found.add(triple.subject)
        elif triple.predicate in _NEIGHBOUR_PREDICATES and triple.object in terms:
            found.add(triple.subject)
    return found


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
