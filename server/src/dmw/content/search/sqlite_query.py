"""What light mode's SQLite FTS5 is asked for a typed query (content.md D-16; the search guide,
`docs/components/content-search.md`).

Pure: `tests/content/search/test_sqlite_query.py` checks the produced strings without a
corpus. Every term is a quoted FTS5 string, so user input is never read as FTS5 syntax;
an alternative's terms are all required, alternatives are joined by `OR`. Fuzzy terms
are not available in light mode: the operation refuses them first (`SearchFeature.FUZZY`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.search.query import FuzzyTerm

if TYPE_CHECKING:
    from dmw.content.search.query import AllTerms, SearchQuery


def fts5_expression(query: SearchQuery) -> str:
    """The `MATCH` expression for `query`."""
    return " OR ".join(f"({_all_terms(alternative)})" for alternative in query.alternatives)


def _all_terms(alternative: AllTerms) -> str:
    quoted = []
    for term in alternative.terms:
        if isinstance(term, FuzzyTerm):
            message = "Light mode has no fuzzy search; the caller checks the features first."
            raise TypeError(message)
        quoted.append('"' + term.text.replace('"', '""') + '"')
    return " ".join(quoted)
