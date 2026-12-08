"""The `RdfSyntax` port: what project content needs from an RDF library, and nothing more.

Parsing, RDFC-1.0 canonicalisation and writing JSON-LD and RDF/XML are the hard, standard
parts; they come from a
library (pyoxigraph in the MVP, `oxigraph_syntax.py`). Everything built on them is DMW
code over its own term types. Synchronous: callers run it in a worker thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.rdf.terms import RdfTriple


@dataclass(frozen=True, slots=True)
class ParsedTurtle:
    """The triples of a Turtle document, with the prefixes it declared."""

    triples: tuple[RdfTriple, ...]
    prefixes: Mapping[str, str]


class RdfSerialisation(StrEnum):
    """The syntaxes besides Turtle a graph is published in (DMW writes its Turtle itself)."""

    JSON_LD = "json_ld"
    RDF_XML = "rdf_xml"


class RdfSyntax(Protocol):
    def parse_turtle(self, content: bytes, *, maximum_triples: int) -> ParsedTurtle:
        """Parse UTF-8 Turtle. Raise `RDF_SYNTAX_INVALID` (with the parser's line and column)
        for anything that is not RDF 1.1 Turtle with absolute IRIs, and
        `CONTENT_LIMIT_EXCEEDED` as soon as it holds more than `maximum_triples`."""
        ...

    def canonicalise_blank_nodes(self, triples: Sequence[RdfTriple]) -> tuple[RdfTriple, ...]:
        """The same triples with their blank nodes relabelled by RDFC-1.0."""
        ...

    def serialise(
        self,
        triples: Sequence[RdfTriple],
        syntax: RdfSerialisation,
        *,
        prefixes: Mapping[str, str],
    ) -> bytes:
        """The triples in `syntax`, in the order given, with `prefixes` where the syntax
        uses them: the same triples and prefixes give the same bytes."""
        ...
