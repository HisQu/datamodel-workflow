"""What light mode's SQLite FTS5 is asked for a typed query (content.md D-16; the search guide,
`docs/components/content-search.md`).

Pure: `tests/content/search/test_sqlite_query.py` checks the produced strings without a
corpus. Every term is a quoted FTS5 string, so user input is never read as FTS5 syntax;
an alternative's terms are all required, alternatives are joined by `OR`. A partial word is
the quoted word with FTS5's prefix mark after the quotes: it matches every word it starts,
as MongoDB Search's word-start index does (`mongo_query.py`), but with no longest start. A
partial word FTS5 cuts into pieces (`St.-Victor`) is those pieces in a row, the last one a
start; MongoDB Search takes any piece. Fuzzy terms are not available in light mode: the
operation refuses them first (`SearchFeature.FUZZY`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.search.query import FuzzyTerm, PartialWord

if TYPE_CHECKING:
    from dmw.content.search.query import AllTerms, SearchQuery


def fts5_expression(query: SearchQuery) -> str:
    """The `MATCH` expression for `query`."""
    return " OR ".join(f"({_all_terms(alternative)})" for alternative in query.alternatives)


def _all_terms(alternative: AllTerms) -> str:
    quoted = []
    for term in alternative.terms:
        match term:
            case FuzzyTerm():
                message = "Light mode has no fuzzy search; the caller checks the features first."
                raise TypeError(message)
            case PartialWord(word=word):
                quoted.append(_quoted(word) + "*")
            case _:
                quoted.append(_quoted(term.text))
    return " ".join(quoted)


def _quoted(text: str) -> str:
    return '"' + text.replace('"', '""') + '"'
