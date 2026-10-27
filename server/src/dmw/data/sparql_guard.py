"""SPARQL that module D runs never calls other servers: the one guard, read before any
engine runs a check query, a SHACL-SPARQL constraint, a knowledge query or a scratch update.

Oxigraph and rdflib would both follow `SERVICE`, and `LOAD`, to other servers over HTTP.
Strings, IRIs and comments are data and are not read. A `\\u` escape outside them is
refused: SPARQL decodes escapes before parsing, so an engine may read one as a keyword.
"""

from __future__ import annotations

import re
from typing import Final

# A prefixed name's escaped character (`ex:\#`) is data too, read before it could start a
# comment or a string; it stays part of the name. A line ends at CR or LF.
_STRINGS_IRIS_AND_COMMENTS: Final = re.compile(
    r"(?P<name_escape>\\[^uU\\])"
    r'|"""(?:[^"\\]|\\.|"(?!""))*"""|\'\'\'(?:[^\'\\]|\\.|\'(?!\'\'))*\'\'\''
    r'|"(?:[^"\\\r\n]|\\.)*"|\'(?:[^\'\\\r\n]|\\.)*\'|<[^<>"{}|^`\\\s]*>|#[^\r\n]*'
)
# Variables, language tags and prefixed names first, so only bare keywords stay words.
_TOKENS: Final = re.compile(
    r"[?$]\w+|@[A-Za-z]+(?:-[A-Za-z0-9]+)*|[\w-]*:[\w.~%-]*|(?P<word>[A-Za-z]+)"
)
_CODEPOINT_ESCAPE: Final = re.compile(r"\\[uU]")
_FEDERATION: Final = "SERVICE"
# Graph management reads or replaces whole graphs, even `SILENT`; `LOAD` fetches from a server.
_REFUSED_IN_UPDATES: Final = frozenset(
    {_FEDERATION, "LOAD", "CLEAR", "DROP", "ADD", "MOVE", "COPY"}
)


def federation_problem(query: str, subject: str) -> str | None:
    """Why `query` may not run, as a sentence about `subject` ("The query"), or `None`."""
    keywords = _keywords(query)
    if keywords is None:
        return f"{subject} uses \\u escapes outside strings and IRIs; write the characters instead."
    if _FEDERATION in keywords:
        return "Federated queries (SERVICE) are not allowed: DMW never calls other servers."
    return None


def update_is_refused(update: str) -> bool:
    """Whether a scratch update calls other servers or manages graphs (even `SILENT`)."""
    keywords = _keywords(update)
    return keywords is None or not keywords.isdisjoint(_REFUSED_IN_UPDATES)


def _keywords(sparql: str) -> frozenset[str] | None:
    """The bare keywords of `sparql` in upper case; `None` if it has escapes outside
    strings and IRIs."""
    unquoted = _STRINGS_IRIS_AND_COMMENTS.sub(
        lambda data: "_" if data["name_escape"] else " ", sparql
    )
    if _CODEPOINT_ESCAPE.search(unquoted) is not None:
        return None
    return frozenset(token["word"].upper() for token in _TOKENS.finditer(unquoted) if token["word"])
