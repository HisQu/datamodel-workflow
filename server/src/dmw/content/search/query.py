"""DMW's one search syntax, parsed into a typed query that no engine owns (content.md D-16).

The syntax is v1's regest search syntax (`legacy/dmw/datamodel-workflow` branch
`feature/onboarding-documentation` at `4e80eb6b1`, `regest_search_parser.py`, whose tests are
the acceptance cases in `test_search_query.py`; v1's newer partial bare words, inventory S-4,
are not taken yet):

- Words separated by spaces must all occur; `AND` between them says the same.
- `OR` separates alternatives; `AND` binds tighter, so `a b OR c` is `(a AND b) OR c`.
- `"…"` is a phrase: its words stand together, in one segment. An unclosed quote is ignored.
- `word~1` and `word~2` match the word with up to one or two edits; `~` alone means two,
  larger numbers are capped at two. `"several words"~n` makes each word fuzzy.
- `AND` and `OR` are operators in any case, when a space follows them.

A query matches a document when one alternative matches it: each of the alternative's
terms occurs somewhere in the document, in any segments (document-level AND, as in v1).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

MAXIMUM_FUZZY_EDITS: Final = 2
_WORD_ENDS: Final = frozenset({"~", '"'})


@dataclass(frozen=True, slots=True)
class PhraseTerm:
    """A word, or several words that stand together in this order in one segment."""

    text: str


@dataclass(frozen=True, slots=True)
class PartialWord:
    """A bare word as v1 means it since `4e80eb6b1` (its parser's `text` node): it matches
    every word it starts, `fried` finds Friedrich. Only v1's parser makes one; the parser
    below still reads a bare word as a `PhraseTerm` until DMW calls v1's (record R1)."""

    word: str


@dataclass(frozen=True, slots=True)
class FuzzyTerm:
    """A word matched with up to `maximum_edits` insertions, deletions, substitutions or
    transpositions."""

    word: str
    maximum_edits: int


type SearchTerm = PhraseTerm | PartialWord | FuzzyTerm


@dataclass(frozen=True, slots=True)
class AllTerms:
    """One alternative: every term occurs in the document."""

    terms: tuple[SearchTerm, ...]


@dataclass(frozen=True, slots=True)
class SearchQuery:
    """Alternatives, any of which matches (OR of ANDs). Never empty."""

    alternatives: tuple[AllTerms, ...]

    @property
    def terms(self) -> tuple[SearchTerm, ...]:
        return tuple(term for alternative in self.alternatives for term in alternative.terms)

    @property
    def is_fuzzy(self) -> bool:
        return any(isinstance(term, FuzzyTerm) for term in self.terms)


def parse_search_query(text: str) -> SearchQuery | None:
    """The query `text` states, or `None` if it states no term."""
    query = text.strip()
    alternatives: list[list[SearchTerm]] = [[]]
    position = 0
    while position < len(query):
        if query[position] == '"':
            position = _read_quoted(query, position, alternatives[-1])
        elif query[position].isspace():
            position += 1
        elif query[position : position + 4].upper() == "AND ":
            position += 3  # every term is required anyway
        elif query[position : position + 3].upper() == "OR ":
            alternatives.append([])
            position += 2
        else:
            position = _read_word(query, position, alternatives[-1])
    kept = tuple(AllTerms(tuple(terms)) for terms in alternatives if terms)
    return SearchQuery(kept) if kept else None


def _read_quoted(query: str, position: int, terms: list[SearchTerm]) -> int:
    """Add the quoted phrase at `position`, or its fuzzy words; return where it ends."""
    closing = query.find('"', position + 1)
    if closing == -1:
        return position + 1  # an unclosed quote is ignored
    words = query[position + 1 : closing].split()
    position = closing + 1
    if position < len(query) and query[position] == "~":
        edits, position = _edits(query, position + 1)
        terms.extend(_fuzzy(word, edits) for word in words)
    elif words:
        terms.append(PhraseTerm(" ".join(words)))
    return position


def _read_word(query: str, position: int, terms: list[SearchTerm]) -> int:
    """Add the word at `position`, fuzzy if `~` follows it; return where it ends."""
    end = position
    while end < len(query) and not query[end].isspace() and query[end] not in _WORD_ENDS:
        end += 1
    word = query[position:end]
    if end < len(query) and query[end] == "~":
        edits, end = _edits(query, end + 1)
        if word:  # a `~` with no word before it is ignored
            terms.append(_fuzzy(word, edits))
    else:
        terms.append(PhraseTerm(word))
    return end


def _edits(query: str, start: int) -> tuple[int, int]:
    """The edit distance written from `start` (two if none), capped, and where it ends."""
    end = start
    while end < len(query) and query[end].isdigit():
        end += 1
    edits = int(query[start:end]) if end > start else MAXIMUM_FUZZY_EDITS
    return min(edits, MAXIMUM_FUZZY_EDITS), end


def _fuzzy(word: str, edits: int) -> SearchTerm:
    """`word~0` asks for no edits: the word itself."""
    return FuzzyTerm(word, edits) if edits > 0 else PhraseTerm(word)
