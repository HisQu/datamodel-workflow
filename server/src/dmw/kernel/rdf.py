"""RDF terms and quads as DMW's own values, and their one byte form (K-5).

In the kernel because knowledge data (D) and the process graph (B, process-governance.md
PG-2) both write it. Neither uses blank nodes: every node has a deterministic IRI (K-3,
K-4). So the
canonical form needs no blank-node labelling: each quad is one N-Quads line in the RDF 1.1
canonical form (canonical N-Triples escapes, a simple literal without `^^xsd:string`), the
lines are deduplicated and sorted by code point, and each ends with `\\n`. TriG groups the
same lines by graph, graphs in sorted order. Equal quads always give equal bytes.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterable

XSD_STRING: Final = "http://www.w3.org/2001/XMLSchema#string"
_IRI_PATTERN: Final = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:[^\x00-\x20<>\"{}|^`\\]*")
_ECHAR: Final = {
    "\b": "\\b",
    "\t": "\\t",
    "\n": "\\n",
    "\f": "\\f",
    "\r": "\\r",
    '"': '\\"',
    "\\": "\\\\",
}


@dataclass(frozen=True, slots=True, order=True)
class Iri:
    """An absolute IRI with no character N-Quads would have to escape."""

    value: str

    def __post_init__(self) -> None:
        if _IRI_PATTERN.fullmatch(self.value) is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                'An IRI must be absolute and contain no spaces, controls or <>"{}|^`\\.',
                details={"field": "iri"},
            )

    def child(self, *segments: str) -> Iri:
        """This IRI with path segments appended, each already safe for an IRI path."""
        return Iri("/".join((self.value, *segments)))


@dataclass(frozen=True, slots=True, order=True)
class Literal:
    """A literal with its lexical form and datatype; `None` is `xsd:string`. Only instance
    data (K-9) carries a language tag: its datatype is then `rdf:langString`, left as `None`."""

    lexical: str
    datatype: Iri | None = None
    language: str | None = None


type Term = Iri | Literal


@dataclass(frozen=True, slots=True)
class Quad:
    subject: Iri
    predicate: Iri
    object: Term
    graph: Iri


def term_text(term: Term) -> str:
    """The canonical N-Quads form of one term."""
    match term:
        case Iri(value=value):
            return f"<{value}>"
        case Literal(lexical=lexical, datatype=datatype, language=language):
            quoted = f'"{_escaped(lexical)}"'
            if language is not None:
                return f"{quoted}@{language}"
            if datatype is None or datatype.value == XSD_STRING:
                return quoted
            return f"{quoted}^^<{datatype.value}>"


def _triple_text(quad: Quad) -> str:
    return f"{term_text(quad.subject)} {term_text(quad.predicate)} {term_text(quad.object)}"


def canonical_n_quads(quads: Iterable[Quad]) -> bytes:
    """The quads as canonical N-Quads: deduplicated, sorted lines, UTF-8."""
    lines = sorted({f"{_triple_text(quad)} {term_text(quad.graph)} .\n" for quad in quads})
    return "".join(lines).encode()


def canonical_n_triples(quads: Iterable[Quad]) -> bytes:
    """The triples of the quads, without their graphs, as canonical N-Triples."""
    lines = sorted({f"{_triple_text(quad)} .\n" for quad in quads})
    return "".join(lines).encode()


def canonical_trig(quads: Iterable[Quad]) -> bytes:
    """The quads as TriG with full IRIs: graphs in sorted order, each with its sorted lines."""
    by_graph: dict[str, set[str]] = defaultdict(set)
    for quad in quads:
        by_graph[term_text(quad.graph)].add(f"  {_triple_text(quad)} .\n")
    blocks = [
        f"{graph} {{\n{''.join(sorted(lines))}}}\n" for graph, lines in sorted(by_graph.items())
    ]
    return "\n".join(blocks).encode()


def sha256_digest(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _escaped(lexical: str) -> str:
    parts: list[str] = []
    for character in lexical:
        escape = _ECHAR.get(character)
        if escape is not None:
            parts.append(escape)
        elif ord(character) < 0x20 or ord(character) == 0x7F:
            parts.append(f"\\u{ord(character):04X}")
        else:
            parts.append(character)
    return "".join(parts)
