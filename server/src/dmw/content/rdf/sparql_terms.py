"""The terms a SPARQL query names, without parsing it (reviews.md R-5), and their rewriting
(curation-ui.md CU-6, V21). Pure.

The check engine decides what SPARQL it accepts (content D-10), so this only scans: full
IRIs `<…>` and prefixed names, outside strings and comments, each prefixed name resolved by
the prefixes the query declares, or failing that the ones its graph declares for it
(`sh:declare`). A scan can only find too much (a name in an unusual position), never miss a
term the query writes out, which is the safe side for flagging items for review.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.content.rdf.terms import Iri

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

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
_LOCAL_NAME: Final = re.compile(r"^[\w-](?:[\w.-]*[\w-])?$")
_NONE_DECLARED: Final[Mapping[str, str]] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class SparqlTerm:
    """One term a query writes, where it writes it."""

    start: int
    end: int
    iri: str | None
    """The absolute IRI it names; `None` for a relative IRI, or a prefixed name whose
    prefix nothing declares, which a scan cannot resolve."""
    prefix: str | None
    """The prefix it is written with (`""` for `:name`); `None` for a full IRI."""
    local: str
    """The local name of a prefixed name; the IRI as written for a full one."""


@dataclass(frozen=True, slots=True)
class SparqlTerms:
    terms: tuple[SparqlTerm, ...]
    prefixes: Mapping[str, str]
    """Each prefix the query may use: what its graph declares for it, then its own `PREFIX`
    lines, which win."""


def sparql_term_tokens(query: str, declared: Mapping[str, str] = _NONE_DECLARED) -> SparqlTerms:
    """Every term the query writes outside strings and comments, in order."""
    matches = list(_TOKEN.finditer(query))
    prefixes = dict(declared)
    prefixes.update(
        (match.group("declared") or "", match.group("namespace"))
        for match in matches
        if match.group("prefix_declaration") is not None
    )
    terms: list[SparqlTerm] = []
    for match in matches:
        if match.group("iri") is not None:
            written = match.group("iri")
            iri = written if _ABSOLUTE_IRI.match(written) is not None else None
            terms.append(SparqlTerm(match.start(), match.end(), iri, None, written))
        elif match.group("local") is not None:
            prefix = match.group("prefix") or ""
            namespace = prefixes.get(prefix)
            local = match.group("local")
            iri = None if namespace is None else f"{namespace}{local}"
            terms.append(SparqlTerm(match.start(), match.end(), iri, prefix, local))
    return SparqlTerms(tuple(terms), MappingProxyType(prefixes))


def sparql_terms(query: str) -> frozenset[str]:
    """The domain terms a query names: relative IRIs and the W3C vocabularies left out."""
    return frozenset(
        term.iri
        for term in sparql_term_tokens(query).terms
        if term.iri is not None and Iri(term.iri).is_domain_term()
    )


def rewritten_sparql(query: str, old: str, new: str) -> tuple[str, int]:
    """The query with the term `old` written as `new`, and how often (curation-ui.md CU-6)."""
    return rewritten_sparql_terms(query, lambda iri: new if iri == old else None)


def rewritten_sparql_terms(
    query: str,
    replacement_of: Callable[[str], str | None],
    declared: Mapping[str, str] = _NONE_DECLARED,
) -> tuple[str, int]:
    """The query with each term `replacement_of` names a replacement for written as that,
    and how many it rewrote. Rewrites the tokens `sparql_term_tokens` finds; strings and
    comments stay as they are. A full IRI stays one. A prefixed name keeps its prefix when
    the replacement lies in the same namespace, else takes another prefix the query may
    use, else becomes a full IRI."""
    scanned = sparql_term_tokens(query, declared)
    parts: list[str] = []
    count = 0
    position = 0
    for term in scanned.terms:
        replacement = None if term.iri is None else replacement_of(term.iri)
        if replacement is None or replacement == term.iri:
            continue
        parts.append(query[position : term.start])
        parts.append(_written(replacement, term.prefix, scanned.prefixes))
        position = term.end
        count += 1
    parts.append(query[position:])
    return "".join(parts), count


def _written(iri: str, prefix: str | None, prefixes: Mapping[str, str]) -> str:
    if prefix is not None:
        for candidate in (prefix, *sorted(name for name in prefixes if name != prefix)):
            namespace = prefixes[candidate]
            local = iri.removeprefix(namespace)
            if iri.startswith(namespace) and _LOCAL_NAME.match(local) is not None:
                return f"{candidate}:{local}"
    return f"<{iri}>"
