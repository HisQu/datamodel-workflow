"""Spec: a release publishes one shapes file, the union of the model version's shapes items
(V14; ontology-releases.md). Every triple of every item is kept, each item's blank nodes stay
its own, the file is the same whatever order the items come in, and its header names each
item. A single item is published as stored, without DMW's item header. A shape two items
describe differently is refused, by name; one they describe alike is not. Fictional shapes."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.ontology_releases.release_shapes import ReleaseShapes, release_shapes
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import Iri
from dmw.kernel.errors import DmwError, ErrorCode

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


def test_a_shape_two_items_describe_differently_is_refused_by_name() -> None:
    stricter = _item("Stricter names", NAMES.replace("sh:minCount 1", "sh:minCount 2"), "01a3@cccc")

    with pytest.raises(DmwError) as refused:
        release_shapes((*ITEMS, stricter), SYNTAX, maximum_triples=LIMIT)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["shapes"] == {
        "http://example.invalid/fictional#PersonShape": ["Persons have names", "Stricter names"]
    }


def test_a_shape_two_items_describe_alike_is_published() -> None:
    again = _item("Names again", NAMES, "01a3@cccc")

    published = release_shapes((*ITEMS, again), SYNTAX, maximum_triples=LIMIT)

    assert published is not None
    assert "# - Names again" in published.decode()


def test_items_that_bind_one_prefix_to_different_namespaces_keep_their_own_iris() -> None:
    elsewhere = QUALITY.replace(
        "<http://example.invalid/fictional#>", "<http://example.invalid/elsewhere#>"
    )
    items = (ITEMS[0], _item("Shapes elsewhere", elsewhere, "01a2@bbbb"))

    published = release_shapes(items, SYNTAX, maximum_triples=LIMIT)

    assert published is not None
    subjects = {
        triple.subject
        for triple in SYNTAX.parse_turtle(published, maximum_triples=LIMIT).triples
        if isinstance(triple.subject, Iri)
    }
    assert subjects == {
        Iri("http://example.invalid/fictional#PersonShape"),
        Iri("http://example.invalid/elsewhere#LabelShape"),
    }


def test_a_prefix_declaration_two_items_make_differently_is_no_shape() -> None:
    declares = '<http://example.invalid/fictional> sh:declare [ sh:prefix "{prefix}" ] .\n'
    items = (
        _item("Persons have names", NAMES + declares.format(prefix="ex"), "01a1@aaaa"),
        _item("Labels", QUALITY + declares.format(prefix="exq"), "01a2@bbbb"),
    )

    published = release_shapes(items, SYNTAX, maximum_triples=LIMIT)

    assert published is not None
    assert published.decode().count("sh:prefix") == 2
