"""Spec: a release publishes one shapes file, the union of the model version's shapes items
(V14; ontology-releases.md). Every triple of every item is kept, each item's blank nodes stay
its own, the file is the same whatever order the items come in, and its header names each
item. A single item is published as stored, without DMW's item header. Fictional shapes."""

from __future__ import annotations

from typing import Final

from dmw.content.ontology_releases.release_shapes import ReleaseShapes, release_shapes
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax

SYNTAX: Final = OxigraphRdfSyntax()
LIMIT: Final = 10_000
HEADER: Final = "# dmw-shapes/1\n# name: {name}\n"
PREFIXES: Final = (
    "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
    "@prefix ex: <http://example.invalid/fictional#> .\n"
)
# Both items label their blank node `_:b1`, as DMW's canonical Turtle does in every file.
NAMES: Final = PREFIXES + (
    "ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property _:b1 .\n"
    "_:b1 sh:path ex:name ; sh:minCount 1 .\n"
)
QUALITY: Final = PREFIXES + (
    "ex:LabelShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property _:b1 .\n"
    "_:b1 sh:path ex:label ; sh:maxCount 1 .\n"
)


def _item(name: str, body: str, reference: str) -> ReleaseShapes:
    return ReleaseShapes(
        name=name, reference=reference, turtle=(HEADER.format(name=name) + body).encode()
    )


ITEMS: Final = (
    _item("Persons have names", NAMES, "01a1@aaaa"),
    _item("DMW ontology quality shapes", QUALITY, "01a2@bbbb"),
)


def test_the_union_keeps_every_items_triples_and_blank_nodes_apart() -> None:
    published = release_shapes(ITEMS, SYNTAX, maximum_triples=LIMIT)

    assert published is not None
    union = SYNTAX.parse_turtle(published, maximum_triples=LIMIT).triples
    parts = [SYNTAX.parse_turtle(item.turtle, maximum_triples=LIMIT).triples for item in ITEMS]
    assert len(union) == sum(len(part) for part in parts)
    blank_nodes = {node for triple in union for node in triple.blank_nodes()}
    assert len(blank_nodes) == 2
    # Each blank node holds its own item's property shape: one path and one bound each.
    described = sorted(
        sorted(triple.predicate.value.rsplit("#")[-1] for triple in union if triple.subject == node)
        for node in blank_nodes
    )
    assert described == [["maxCount", "path"], ["minCount", "path"]]


def test_the_file_is_stable_and_names_its_items() -> None:
    forwards = release_shapes(ITEMS, SYNTAX, maximum_triples=LIMIT)
    backwards = release_shapes(ITEMS[::-1], SYNTAX, maximum_triples=LIMIT)

    assert forwards == backwards
    assert forwards is not None
    text = forwards.decode()
    assert text.index("- DMW ontology quality shapes") < text.index("- Persons have names")


def test_one_item_is_published_as_stored_and_none_publishes_nothing() -> None:
    assert release_shapes(ITEMS[:1], SYNTAX, maximum_triples=LIMIT) == NAMES.encode()
    assert release_shapes((), SYNTAX, maximum_triples=LIMIT) is None
