"""The one shapes file of an ontology release (V14). Pure.

A model version may hold several shapes items, and DMW checks each on its own. A release
publishes one shapes file: the union of their graphs. Every triple of every item is kept, and
each item's blank nodes stay its own, so no two items' nodes merge. The items come in a stable
order, by name and then reference, and the file's header names them. A single item is published
as it is stored, without DMW's item header.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.project.rdf_item_files import rdf_item_body
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.terms import BlankNode, RdfTriple
from dmw.content.rdf.turtle_writer import turtle_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.rdf.ports import RdfSyntax


@dataclass(frozen=True, slots=True)
class ReleaseShapes:
    """One shapes item of the released model version."""

    name: str
    reference: str
    """Its version reference, which orders items of the same name."""
    turtle: bytes
    """The stored item, with DMW's item header."""


def release_shapes(
    items: Sequence[ReleaseShapes], syntax: RdfSyntax, *, maximum_triples: int
) -> bytes | None:
    """The release's shapes file, or None for a model version without shapes items."""
    ordered = sorted(items, key=lambda item: (item.name, item.reference))
    if not ordered:
        return None
    if len(ordered) == 1:
        return rdf_item_body(ordered[0].turtle)
    triples: list[RdfTriple] = []
    prefixes: dict[str, str] = {}
    for index, item in enumerate(ordered, start=1):
        parsed = syntax.parse_turtle(item.turtle, maximum_triples=maximum_triples)
        triples.extend(_kept_apart(triple, f"s{index}_") for triple in parsed.triples)
        for prefix, namespace in parsed.prefixes.items():
            prefixes.setdefault(prefix, namespace)
    header = ("The union of these shapes items:", *(f"- {item.name}" for item in ordered))
    graph = canonical_graph(triples, syntax)
    return turtle_text(graph, header_lines=header, prefixes=prefixes).encode("utf-8")


def _kept_apart(triple: RdfTriple, prefix: str) -> RdfTriple:
    subject, object_ = triple.subject, triple.object
    return RdfTriple(
        subject=BlankNode(f"{prefix}{subject.label}")
        if isinstance(subject, BlankNode)
        else subject,
        predicate=triple.predicate,
        object=BlankNode(f"{prefix}{object_.label}") if isinstance(object_, BlankNode) else object_,
    )
