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
        if _ABSOLUTE_IRI.match(iri) is not None and Iri(iri).is_domain_term()
    )


_LOCAL_NAME: Final = re.compile(r"^[\w-](?:[\w.-]*[\w-])?$")


def rewritten_sparql(query: str, old: str, new: str) -> tuple[str, int]:
    """The query with the term `old` written as `new`, and how often (curation-ui.md CU-6).

    Rewrites the same tokens `sparql_terms` finds: full IRIs, and prefixed names of declared
    prefixes. A prefixed name keeps its prefix when `new` lies in the same namespace;
    otherwise it becomes a full IRI. Strings and comments stay as they are.
    """
    prefixes: dict[str, str] = {}
    parts: list[str] = []
    count = 0
    position = 0
    for match in _TOKEN.finditer(query):
        if match.group("prefix_declaration") is not None:
            prefixes[match.group("declared") or ""] = match.group("namespace")
            continue
        replacement: str | None = None
        if match.group("iri") is not None and match.group("iri") == old:
            replacement = f"<{new}>"
        elif match.group("local") is not None:
            prefix = match.group("prefix") or ""
            namespace = prefixes.get(prefix)
            if namespace is not None and f"{namespace}{match.group('local')}" == old:
                local = new.removeprefix(namespace)
                same_namespace = new.startswith(namespace) and _LOCAL_NAME.match(local)
                replacement = f"{prefix}:{local}" if same_namespace else f"<{new}>"
        if replacement is not None:
            parts.append(query[position : match.start()])
            parts.append(replacement)
            position = match.end()
            count += 1
    parts.append(query[position:])
    return "".join(parts), count
