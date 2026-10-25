"""Compare a graph a target holds with what it held right after DMW wrote it (K-7, the
export guard). A target may store a typed literal in another lexical form (QLever and
Oxigraph canonicalise numbers and times), so graphs are compared by value: the same triples
give the same digest however each side wrote them. Pure."""

from __future__ import annotations

import re
from typing import Final

from dmw.data.knowledge.graphs.ntriples import read_ntriples
from dmw.kernel.digests import sha256_digest
from dmw.kernel.rdf import Iri, Literal, Quad, canonical_n_triples

_XSD: Final = "http://www.w3.org/2001/XMLSchema#"
_INTEGERS: Final = frozenset(
    f"{_XSD}{name}"
    for name in (
        "integer",
        "int",
        "long",
        "short",
        "byte",
        "nonNegativeInteger",
        "positiveInteger",
        "nonPositiveInteger",
        "negativeInteger",
        "unsignedInt",
        "unsignedLong",
        "unsignedShort",
        "unsignedByte",
    )
)
_FRACTION: Final = re.compile(r"(\.\d*?)0+(?=Z|[+-]\d\d:\d\d|$)")


def comparison_digest(n_triples: bytes) -> str:
    """The digest of the graph's triples by value. A body that is not N-Triples of IRIs and
    literals has the digest of its raw bytes, which differs from any graph DMW wrote."""
    lines: set[str] = set()
    try:
        for raw in n_triples.decode("utf-8").splitlines():
            if not raw.strip():
                continue
            subject, predicate, value = read_ntriples(raw.strip())
            lines.add(_line(subject, predicate, value))
    except (ValueError, UnicodeDecodeError):
        return sha256_digest(b"unreadable:" + n_triples)
    return sha256_digest("".join(sorted(lines)).encode())


def _line(subject: Iri, predicate: Iri, value: Iri | Literal) -> str:
    placeholder = Iri("urn:dmw:comparison")
    normal = _normalised(value) if isinstance(value, Literal) else value
    return canonical_n_triples([Quad(subject, predicate, normal, placeholder)]).decode()


def _normalised(literal: Literal) -> Literal:
    if literal.language is not None:
        return Literal(literal.lexical, None, literal.language.lower())
    datatype = literal.datatype.value if literal.datatype is not None else None
    if datatype in _INTEGERS:
        try:
            return Literal(str(int(literal.lexical)), Iri(f"{_XSD}integer"))
        except ValueError:
            return literal
    if datatype == f"{_XSD}dateTime":
        return Literal(_FRACTION.sub(r"\1", literal.lexical).replace(".Z", "Z"), literal.datatype)
    if datatype == f"{_XSD}boolean":
        return Literal("true" if literal.lexical in {"true", "1"} else "false", literal.datatype)
    return literal
