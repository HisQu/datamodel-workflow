"""Spec: the writer's opt-in wrapping for text spliced into hand-written files (the ontology
loop's upstream patches): an object list too long for its line is written one object per line,
one step further in, and an inline blank node among them closes at the indent it opens at.
Canonical Turtle never wraps. Fictional names."""

from __future__ import annotations

from typing import Final

from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.turtle_writer import subject_blocks

SYNTAX: Final = OxigraphRdfSyntax()
PREFIXES: Final = {"ex": "https://example.invalid/onto#"}
SOURCE: Final = b"""
@prefix ex: <https://example.invalid/onto#> .
ex:Office ex:held ex:Abbot , [ ex:by ex:Prior ] .
"""


def _graph() -> CanonicalGraph:
    return canonical_graph(SYNTAX.parse_turtle(SOURCE, maximum_triples=100).triples, SYNTAX)


def test_wrapped_blank_nodes_close_where_they_open() -> None:
    (block,) = subject_blocks(_graph(), prefixes=PREFIXES, wrap_width=20)

    assert block.splitlines() == [
        "ex:Office ex:held ex:Abbot ,",
        "        [",
        "            ex:by ex:Prior",
        "        ] .",
    ]


def test_canonical_turtle_never_wraps() -> None:
    (block,) = subject_blocks(_graph(), prefixes=PREFIXES)

    assert block.splitlines()[0] == "ex:Office ex:held ex:Abbot , ["
