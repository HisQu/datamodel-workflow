"""What light mode's SQLite FTS5 is asked for a typed query (content.md D-16; the search guide,
`docs/components/content-search.md`).

Pure: `tests/content/search/test_sqlite_query.py` checks the produced strings without a
corpus. Every term is a quoted FTS5 string, so user input is never read as FTS5 syntax;
an alternative's terms are joined by `AND`, alternatives by `OR`. A partial word is
the quoted word with FTS5's prefix mark after the quotes: it matches every word it starts,
as MongoDB Search's word-start index does (`mongo_query.py`), but with no longest start. A
partial word of several pieces (`St.-Victor`) is each piece as a start, any of them, as
MongoDB Search's `text` takes any. Fuzzy terms are not available in light mode: the
operation refuses them first (`SearchFeature.FUZZY`).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from dmw.content.search.matching import without_accents
from dmw.content.search.query import FuzzyTerm, PartialWord

if TYPE_CHECKING:
    from dmw.content.search.query import AllTerms, SearchQuery

_PIECE: Final = re.compile(r"[^\W_]+")
"""A run of letters and digits: roughly where FTS5's `unicode61` and MongoDB's standard
tokenizer cut a word, as the hit locator cuts it (`matching._WORD`)."""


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
                quoted.append(_word_starts(word))
            case _:
                quoted.append(_quoted(term.text))
    return " AND ".join(quoted)


def _word_starts(word: str) -> str:
    """Each piece FTS5's tokenizer would cut from `word` as a start, any of them. Accents go
    first, as `remove_diacritics` drops them: a decomposed accent is no word break."""
    pieces = [_quoted(piece) + "*" for piece in _PIECE.findall(without_accents(word))] or [
        _quoted(word) + "*"
    ]
    return pieces[0] if len(pieces) == 1 else "(" + " OR ".join(pieces) + ")"


def _quoted(text: str) -> str:
    return '"' + text.replace('"', '""') + '"'
