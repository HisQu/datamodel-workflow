"""Read one canonical N-Triples line back into DMW's own terms (K-9): module B stores an
instance-data statement's triples as such lines (its `n_triples_line`), and graphs are built
from the recorded facts. Only IRIs and literals occur; a blank node is refused before it is
recorded. The lines are canonical, so a small reader is enough."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from dmw.kernel.rdf import Iri, Literal, Term

if TYPE_CHECKING:
    from collections.abc import Callable

_IRI: Final = r"<([^>]*)>"
_LINE: Final = re.compile(
    rf'^{_IRI} {_IRI} (?:{_IRI}|"((?:[^"\\]|\\.)*)"(?:@([A-Za-z0-9-]+)|\^\^{_IRI})?) \.$'
)
_ESCAPES: Final = {"t": "\t", "b": "\b", "n": "\n", "r": "\r", "f": "\f", '"': '"', "\\": "\\"}
_ESCAPE: Final = re.compile(r"\\(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8})|(.))")
_STRING: Final = "http://www.w3.org/2001/XMLSchema#string"


def read_ntriples(line: str) -> tuple[Iri, Iri, Term]:
    """The subject, predicate and object of a line with one triple."""
    match = _LINE.match(line)
    if match is None:
        message = "a statement line holds exactly one triple of IRIs and literals"
        raise ValueError(message)
    subject, predicate, object_iri, lexical, language, datatype = match.groups()
    value: Term
    if object_iri is not None:
        value = Iri(_unescaped(object_iri))
    elif language is not None:
        value = Literal(_unescaped(lexical), None, language)
    else:
        value = Literal(
            _unescaped(lexical),
            None if datatype is None or datatype == _STRING else Iri(_unescaped(datatype)),
        )
    return Iri(_unescaped(subject)), Iri(_unescaped(predicate)), value


def _unescaped(text: str) -> str:
    def replace(match: re.Match[str]) -> str:
        short, long, single = match.groups()
        if short is not None or long is not None:
            return chr(int(short or long, 16))
        return _ESCAPES.get(single, match.group(0))

    return _ESCAPE.sub(replace, text)


def with_iris_renamed(line: str, rename: Callable[[str], str]) -> str:
    """`line` with its subject and an IRI object as `rename` names them; the rest stays as
    written, so a canonical line stays canonical."""
    match = _LINE.match(line)
    if match is None:
        message = "a statement line holds exactly one triple of IRIs and literals"
        raise ValueError(message)
    renamed = line
    # The object first, so the subject's place in the line still holds.
    for group in (3, 1):
        if (iri := match.group(group)) is not None:
            start, end = match.span(group)
            renamed = renamed[:start] + rename(iri) + renamed[end:]
    return renamed
