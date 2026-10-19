"""The `RdfSyntax` port: what project content needs from an RDF library, and nothing more.

Parsing and RDFC-1.0 canonicalisation are the hard, standard parts; they come from a
library (pyoxigraph in the MVP, `oxigraph_syntax.py`). Everything built on them is DMW
code over its own term types. Synchronous: callers run it in a worker thread.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.rdf.terms import RdfTriple


@dataclass(frozen=True, slots=True)
class ParsedTurtle:
    """The triples of a Turtle document, with the prefixes it declared."""

    triples: tuple[RdfTriple, ...]
    prefixes: Mapping[str, str]


class RdfSyntax(Protocol):
    def parse_turtle(self, content: bytes, *, maximum_triples: int) -> ParsedTurtle:
        """Parse UTF-8 Turtle. Raise `RDF_SYNTAX_INVALID` (with the parser's line and column)
        for anything that is not RDF 1.1 Turtle with absolute IRIs, and
        `CONTENT_LIMIT_EXCEEDED` as soon as it holds more than `maximum_triples`."""
        ...

    def canonicalise_blank_nodes(self, triples: Sequence[RdfTriple]) -> tuple[RdfTriple, ...]:
        """The same triples with their blank nodes relabelled by RDFC-1.0."""
        ...
