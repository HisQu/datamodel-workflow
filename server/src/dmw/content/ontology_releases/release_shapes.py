"""The one shapes file of an ontology release (V14). Pure.

A model version may hold several shapes items, and DMW checks each on its own. A release
publishes one shapes file: the union of their graphs. Every triple of every item is kept, and
each item's blank nodes stay its own, so no two items' nodes merge. The items come in a stable
order, by name and then reference, and the file's header names them. A single item is published
as it is stored, without DMW's item header.

A shape two items describe differently is refused: in the union its constraints would merge
into one shape that neither item's check ran. Two items that describe it identically are fine.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from pydantic import JsonValue

from dmw.content.project.rdf_item_files import rdf_item_body
from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.terms import SHACL_NAMESPACE, BlankNode, Iri, RdfTriple
from dmw.content.rdf.turtle_writer import turtle_text
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.rdf.ports import RdfSyntax
    from dmw.content.rdf.terms import Subject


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
    """The release's shapes file, or None for a model version without shapes items.
    `INVALID_VALUE`, naming the shapes, when two items describe one shape differently."""
    ordered = sorted(items, key=lambda item: (item.name, item.reference))
    if not ordered:
        return None
    if len(ordered) == 1:
        return rdf_item_body(ordered[0].turtle)
    triples: list[RdfTriple] = []
    prefixes: dict[str, str] = {}
    described: defaultdict[Iri, dict[CanonicalGraph, str]] = defaultdict(dict)
    for index, item in enumerate(ordered, start=1):
        parsed = syntax.parse_turtle(item.turtle, maximum_triples=maximum_triples)
        for shape, description in _shapes(parsed.triples, syntax).items():
            described[shape].setdefault(description, item.name)
        triples.extend(_kept_apart(triple, f"s{index}_") for triple in parsed.triples)
        for prefix, namespace in parsed.prefixes.items():
            prefixes.setdefault(prefix, namespace)
    _refuse_differing(described)
    header = ("The union of these shapes items:", *(f"- {item.name}" for item in ordered))
    graph = canonical_graph(triples, syntax)
    return turtle_text(graph, header_lines=header, prefixes=prefixes).encode("utf-8")


def _shapes(triples: Sequence[RdfTriple], syntax: RdfSyntax) -> dict[Iri, CanonicalGraph]:
    """Each named subject with a SHACL predicate, as all it holds, blank nodes included."""
    by_subject: defaultdict[Subject, list[RdfTriple]] = defaultdict(list)
    for triple in triples:
        by_subject[triple.subject].append(triple)
    shapes: dict[Iri, CanonicalGraph] = {}
    for subject, own in by_subject.items():
        if isinstance(subject, Iri) and any(
            triple.predicate.value.startswith(SHACL_NAMESPACE) for triple in own
        ):
            shapes[subject] = canonical_graph(_held(subject, by_subject), syntax)
    return shapes


def _held(subject: Subject, by_subject: dict[Subject, list[RdfTriple]]) -> list[RdfTriple]:
    held: list[RdfTriple] = []
    pending: list[Subject] = [subject]
    seen: set[Subject] = set()
    while pending:
        if (node := pending.pop()) not in seen:
            seen.add(node)
            for triple in by_subject.get(node, ()):
                held.append(triple)
                if isinstance(triple.object, BlankNode):
                    pending.append(triple.object)
    return held


def _refuse_differing(described: dict[Iri, dict[CanonicalGraph, str]]) -> None:
    differing = {
        shape.value: sorted(by_item.values())
        for shape, by_item in sorted(described.items(), key=lambda entry: entry[0].value)
        if len(by_item) > 1
    }
    if differing:
        named = "; ".join(f"{shape} ({', '.join(items)})" for shape, items in differing.items())
        shapes: dict[str, JsonValue] = {
            shape: list[JsonValue](items) for shape, items in differing.items()
        }
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"Shapes items describe the same shape differently: {named}. A release publishes "
            "one shapes file, where they would merge into a shape neither item checked; keep "
            "each shape in one item.",
            details={"field": "shapes", "shapes": shapes},
        )


def _kept_apart(triple: RdfTriple, prefix: str) -> RdfTriple:
    subject, object_ = triple.subject, triple.object
    return RdfTriple(
        subject=BlankNode(f"{prefix}{subject.label}")
        if isinstance(subject, BlankNode)
        else subject,
        predicate=triple.predicate,
        object=BlankNode(f"{prefix}{object_.label}") if isinstance(object_, BlankNode) else object_,
    )
