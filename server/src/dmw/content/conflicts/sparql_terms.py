"""The terms a SPARQL query names, without parsing it (reviews.md R-5). Pure.

The check engine decides what SPARQL it accepts (content D-10), so this only scans: full
IRIs `<…>` and prefixed names of the prefixes the query declares, outside strings and
comments. Relative IRIs and the W3C vocabularies are left out. A scan can only find too
much (a name in an unusual position), never miss a term the query writes out, which is
the safe side for flagging items for review.
"""

from __future__ import annotations

import re
from typing import Final

from dmw.content.rdf.terms import Iri

_TOKEN: Final = re.compile(
    r"""
    (?P<string>'''(?:[^'\\]|\\.|'(?!''))*'''|\"\"\"(?:[^"\\]|\\.|"(?!""))*\"\"\"
        |'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")
    | (?P<comment>\#[^\n]*)
    | (?P<prefix_declaration>(?i:PREFIX)\s+(?P<declared>[A-Za-z][\w.-]*)?:\s*
        <(?P<namespace>[^<>"{}|^`\\\s]*)>)
    | <(?P<iri>[^<>"{}|^`\\\s]*)>
    | (?<![\w?$:])(?P<prefix>[A-Za-z][\w.-]*)?:(?P<local>[\w-](?:[\w.-]*[\w-])?)
    """,
    re.VERBOSE,
)
_ABSOLUTE_IRI: Final = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def sparql_terms(query: str) -> frozenset[str]:
    prefixes: dict[str, str] = {}
    full_iris: set[str] = set()
    prefixed_names: list[tuple[str, str]] = []
    for match in _TOKEN.finditer(query):
        if match.group("prefix_declaration") is not None:
            prefixes[match.group("declared") or ""] = match.group("namespace")
        elif match.group("iri") is not None:
            full_iris.add(match.group("iri"))
        elif match.group("local") is not None:
            prefixed_names.append((match.group("prefix") or "", match.group("local")))
    full_iris.update(
        f"{prefixes[prefix]}{local}" for prefix, local in prefixed_names if prefix in prefixes
    )
    return frozenset(
        iri
        for iri in full_iris
        if _ABSOLUTE_IRI.match(iri) is not None and not Iri(iri).is_w3c_vocabulary_term()
    )
