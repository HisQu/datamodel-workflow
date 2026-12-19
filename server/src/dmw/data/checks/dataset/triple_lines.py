"""Triples as the engine port's N-Triples lines, read without an RDF library. Pure.

A line is `<subject> <predicate> <object>` without its final ` .`. Subjects and predicates hold no
space (IRIs and blank-node labels cannot), so the first two spaces split a line.
"""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING, Final
from urllib.parse import urlparse

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.data.checks.dataset.ports import TripleLine

_RDF_TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
_OWL_THING: Final = "<http://www.w3.org/2002/07/owl#Thing>"
_W3C_VOCABULARIES: Final = (
    "<http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "<http://www.w3.org/2000/01/rdf-schema#",
    "<http://www.w3.org/2002/07/owl#",
    "<http://www.w3.org/2001/XMLSchema#",
    "<http://www.w3.org/ns/shacl#",
)
SKOLEM_PREFIX: Final = "https://rdflib.github.io/.well-known/genid/rdflib/"
"""The IRIs a derivation rule has always seen for the closure's blank nodes (rdflib's
skolem form), kept so that a rule's answers stay the same."""
_RDFLIB_GENID_PATH: Final = "/.well-known/genid/rdflib/"
_GENID_PATH: Final = "/.well-known/genid/"
_ESCAPES: Final = {
    "t": "\t",
    "b": "\b",
    "n": "\n",
    "r": "\r",
    "f": "\f",
    '"': '"',
    "'": "'",
    "\\": "\\",
}
_ESCAPE: Final = re.compile(r"\\(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8})|(.))")


def terms(line: TripleLine) -> tuple[str, str, str]:
    subject, predicate, object_ = line.split(" ", 2)
    return subject, predicate, object_


def subject_of(line: TripleLine) -> str:
    return line.split(" ", 1)[0]


def is_blank(term: str) -> bool:
    return term.startswith("_:")


def is_iri(term: str) -> bool:
    return term.startswith("<")


def is_bookkeeping(line: TripleLine) -> bool:
    """A triple that holds for everything and would trip shapes: `?x rdf:type owl:Thing`, and a
    triple about a W3C vocabulary's own term."""
    subject, predicate, object_ = terms(line)
    return (predicate == _RDF_TYPE and object_ == _OWL_THING) or subject.startswith(
        _W3C_VOCABULARIES
    )


def skolemised(lines: Iterable[TripleLine]) -> list[TripleLine]:
    """Each blank node as the IRI `SKOLEM_PREFIX` + its label."""
    return [" ".join(_skolem(term) for term in terms(line)) for line in lines]


def deskolemised(line: TripleLine) -> TripleLine:
    subject, predicate, object_ = terms(line)
    return f"{_unskolem(subject)} {predicate} {_unskolem(object_)}"


def literal_lexical(term: str) -> str | None:
    """The lexical form of an N-Triples literal, its escapes read; `None` for another term."""
    if not term.startswith('"'):
        return None
    closing = term.rfind('"')
    return _ESCAPE.sub(_unescaped, term[1:closing])


def _skolem(term: str) -> str:
    return f"<{SKOLEM_PREFIX}{term[2:]}>" if is_blank(term) else term


def _unskolem(term: str) -> str:
    """A skolem IRI as the blank node it stands for, as rdflib reads one: under any host, a path
    that begins with `/.well-known/genid/rdflib/` (and no parameters, query or fragment) names
    the node of that label; another `/.well-known/genid/` path, a node of its own per IRI."""
    if not is_iri(term):
        return term
    parsed = urlparse(term[1:-1])
    plain = not (parsed.params or parsed.query or parsed.fragment)
    if plain and parsed.path.rfind(_RDFLIB_GENID_PATH) == 0:
        return f"_:{parsed.path[len(_RDFLIB_GENID_PATH) :]}"
    if parsed.path.rfind(_GENID_PATH) == 0:
        return f"_:genid{hashlib.sha256(term.encode()).hexdigest()[:32]}"
    return term


def _unescaped(match: re.Match[str]) -> str:
    short, long, character = match.groups()
    if short is not None or long is not None:
        return chr(int(short or long, 16))
    return _ESCAPES.get(character, character)
