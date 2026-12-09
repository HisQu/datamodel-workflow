"""What a subject holds in a graph: its triples and, through each blank-node object, all that
node holds in turn. Pure."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from dmw.content.rdf.terms import BlankNode

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from dmw.content.rdf.terms import RdfTriple, Subject


def triples_by_subject(triples: Iterable[RdfTriple]) -> dict[Subject, list[RdfTriple]]:
    """The triples grouped by their subject, for `held_by`."""
    grouped: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in triples:
        grouped[triple.subject].append(triple)
    return dict(grouped)


def held_by(
    subject: Subject, by_subject: Mapping[Subject, Sequence[RdfTriple]]
) -> frozenset[RdfTriple]:
    """`subject`'s triples and, following blank-node objects, every triple the blank nodes it
    reaches hold; each node once, so a cycle ends."""
    held: set[RdfTriple] = set()
    pending: list[Subject] = [subject]
    seen: set[Subject] = set()
    while pending:
        if (node := pending.pop()) in seen:
            continue
        seen.add(node)
        for triple in by_subject.get(node, ()):
            held.add(triple)
            if isinstance(triple.object, BlankNode):
                pending.append(triple.object)
    return frozenset(held)
