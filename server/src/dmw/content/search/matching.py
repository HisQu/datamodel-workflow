"""A typed query matched against plain text in Python, the same way for every engine.

The engines find and rank documents. This module shows where a found document matches:
the segment and a snippet with its matches as character spans, never as marks in the text,
since texts hold brackets of their own (#218). Artifact search uses it to match
the few items of a model version, which need no index. Words are compared case- and
accent-folded, as the engines' analyzers fold them; fuzzy words allow the query's edits
(insertions, deletions, substitutions and adjacent transpositions); a partial word matches
the words it starts, or any of them if it holds several (`St.-Victor`, as MongoDB Search's
`text` takes any), and the whole word is marked.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.domain.documents import SearchSnippet
from dmw.content.search.query import FuzzyTerm, PartialWord, PhraseTerm
from dmw.content.search.segment_texts import own_segment_texts, pieces_within

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.domain.documents import CorpusDocument
    from dmw.content.search.query import SearchQuery, SearchTerm
    from dmw.content.search.segment_texts import SegmentText
    from dmw.kernel.refs import SegmentPath

SNIPPET_WORDS: Final = 16
_WORDS_BEFORE_MATCH: Final = 3
_WORD: Final = re.compile(r"[^\W_]+")
_COMBINING_MARKS: Final = re.compile(
    "[\u0300-\u036f\u1ab0-\u1aff\u1dc0-\u1dff\u20d0-\u20ff\ufe20-\ufe2f]"
)
"""The combining diacritical mark blocks: what NFKD splits off accented letters."""


@dataclass(frozen=True, slots=True)
class _Word:
    start: int
    end: int
    folded: str


@dataclass(frozen=True, slots=True)
class LocatedHit:
    segment_path: SegmentPath | None
    """`None`: the match is in the document's own text, outside every segment below it."""
    snippet: SearchSnippet


@dataclass(frozen=True, slots=True)
class LocatedUnit:
    """A unit hit's snippet and its context's, each from its piece holding most terms."""

    snippet: SearchSnippet
    context: SearchSnippet | None


def fold(text: str) -> str:
    """Lower case without accents: `Münstér` and `munster` fold alike."""
    return without_accents(unicodedata.normalize("NFKD", text)).casefold()


def without_accents(text: str) -> str:
    """`text` without its accents, however typed: a decomposed `I` and acute accent (`Í`)
    is one letter `I`, not a word break."""
    return _COMBINING_MARKS.sub("", unicodedata.normalize("NFD", text))


@dataclass(frozen=True, slots=True)
class _PreparedTerm:
    words: tuple[str, ...]
    """The term's folded words, in order."""
    edits: int
    partial: bool
    """Any of the words may be the start of a longer word (`PartialWord`)."""

    def could_occur_in(self, folded_text: str) -> bool:
        """A cheap first test: an exact term's first word is in the folded text, or any word
        of a partial one."""
        if self.partial:
            return any(word in folded_text for word in self.words)
        return bool(self.words) and (self.edits > 0 or self.words[0] in folded_text)


def text_matches(query: SearchQuery, texts: Sequence[str]) -> bool:
    """Whether an alternative's every term occurs in one of `texts` (a phrase within one)."""
    found = _terms_found(query, texts)
    return any(
        all(_prepared(term) in found for term in alternative.terms)
        for alternative in query.alternatives
    )


def distinct_terms(query: SearchQuery) -> int:
    """How many terms the query has once folded: `Alpha alpha` has one."""
    return len({_prepared(term) for term in query.terms})


def matched_terms(query: SearchQuery, text: str) -> int:
    """How many of the query's distinct terms occur in `text`."""
    return len(_terms_found(query, [text]))


def text_start(text: str) -> SearchSnippet:
    """A snippet of `text`'s first words, nothing marked: for a hit found without words."""
    return _snippet(text, _words(text), [])


def text_snippet(query: SearchQuery, text: str) -> SearchSnippet | None:
    """A snippet of `text` around its first match, or `None` if no term occurs in it."""
    words = _words(text)
    spans = [
        span for term in dict.fromkeys(map(_prepared, query.terms)) for span in _spans(term, words)
    ]
    return _snippet(text, words, spans) if spans else None


def locate_hit(
    document: CorpusDocument, query: SearchQuery, *, segment_type: str | None
) -> LocatedHit:
    """The segment holding most of the query's terms (the first on a tie), counted over
    all its pieces, and a snippet of its piece that holds most. A document whose matches an
    engine's analyzer saw but this one doesn't gets its first segment and the start of its
    text."""
    pieces = [
        piece
        for piece in own_segment_texts(document)
        if segment_type is None or piece.segment_type == segment_type
    ]
    if not pieces:
        return LocatedHit(None, _snippet(document.text, _words(document.text), []))
    best = _best_piece(pieces, query)
    return LocatedHit(best.piece.segment_path, _snippet(best.piece.text, best.words, best.spans))


def locate_unit(
    document: CorpusDocument,
    unit: SegmentPath,
    context: SegmentPath | None,
    query: SearchQuery,
) -> LocatedUnit:
    """A unit hit's snippet from its own text, and its context's (R-5 within each); the
    context is `None` where the unit has none."""
    pieces = tuple(own_segment_texts(document))
    unit_pieces = pieces_within(pieces, unit)
    context_pieces = () if context is None else pieces_within(pieces, context)
    return LocatedUnit(
        snippet=_best_snippet(unit_pieces, query),
        context=_best_snippet(context_pieces, query) if context_pieces else None,
    )


def _best_snippet(pieces: Sequence[SegmentText], query: SearchQuery) -> SearchSnippet:
    if not pieces:
        return SearchSnippet("", ())
    best = _best_piece(pieces, query)
    return _snippet(best.piece.text, best.words, best.spans)


def _best_piece(pieces: Sequence[SegmentText], query: SearchQuery) -> _PieceMatch:
    """The piece holding most terms of the segment holding most (the first on a tie); the
    first piece, unmatched, if none holds a term an engine's analyzer saw."""
    terms = tuple(dict.fromkeys(_prepared(term) for term in query.terms))
    by_segment: dict[str, list[SegmentText]] = {}
    for piece in pieces:
        by_segment.setdefault(f"{piece.segment_path} {piece.segment_type}", []).append(piece)
    best: _PieceMatch | None = None
    best_count = 0
    for segment_pieces in by_segment.values():
        matches = [_piece_match(piece, terms) for piece in segment_pieces]
        count = len(frozenset().union(*(match.terms for match in matches)))
        if count > best_count:
            best_count = count
            best = max(matches, key=lambda match: len(match.terms))  # the first on a tie
            if best_count == len(terms):
                break  # no later segment can hold more
    if best is None:
        first = pieces[0]
        return _PieceMatch(first, _words(first.text), [], frozenset())
    return best


@dataclass(frozen=True, slots=True)
class _PieceMatch:
    piece: SegmentText
    words: list[_Word]
    spans: list[tuple[int, int]]
    terms: frozenset[_PreparedTerm]


def _piece_match(piece: SegmentText, terms: Sequence[_PreparedTerm]) -> _PieceMatch:
    """The terms one piece holds, and where; a phrase stays within the piece."""
    folded = fold(piece.text)
    candidates = [term for term in terms if term.could_occur_in(folded)]
    if not candidates:
        return _PieceMatch(piece, [], [], frozenset())
    words = _words(piece.text)
    found = {term: spans for term in candidates if (spans := _spans(term, words))}
    return _PieceMatch(
        piece, words, [span for spans in found.values() for span in spans], frozenset(found)
    )


def _terms_found(query: SearchQuery, texts: Sequence[str]) -> set[_PreparedTerm]:
    terms = {_prepared(term) for term in query.terms}
    found: set[_PreparedTerm] = set()
    for text in texts:
        folded = fold(text)
        candidates = [term for term in terms - found if term.could_occur_in(folded)]
        if candidates:
            words = _words(text)
            found.update(term for term in candidates if _spans(term, words))
    return found


def _prepared(term: SearchTerm) -> _PreparedTerm:
    words = tuple(match.group() for match in _WORD.finditer(fold(_term_text(term))))
    return _PreparedTerm(
        words,
        term.maximum_edits if isinstance(term, FuzzyTerm) else 0,
        partial=isinstance(term, PartialWord),
    )


def _words(text: str) -> list[_Word]:
    return [
        _Word(match.start(), match.end(), fold(match.group())) for match in _WORD.finditer(text)
    ]


def _spans(term: _PreparedTerm, words: Sequence[_Word]) -> list[tuple[int, int]]:
    """Word index ranges `[first, last)` where `term` occurs."""
    wanted = term.words
    if not wanted:
        return []
    if term.partial:
        return [
            (index, index + 1)
            for index, word in enumerate(words)
            if any(word.folded.startswith(start) for start in wanted)
        ]
    return [
        (first, first + len(wanted))
        for first in range(len(words) - len(wanted) + 1)
        if all(
            _within_edits(words[first + offset].folded, word, term.edits)
            for offset, word in enumerate(wanted)
        )
    ]


def _term_text(term: SearchTerm) -> str:
    return term.text if isinstance(term, PhraseTerm) else term.word


def _within_edits(found: str, wanted: str, edits: int) -> bool:
    """Optimal string alignment distance ≤ `edits`, stopping early once it can't be."""
    if found == wanted:
        return True
    if edits == 0 or abs(len(found) - len(wanted)) > edits:
        return False
    before: list[int] | None = None
    previous = list(range(len(wanted) + 1))
    for row, found_character in enumerate(found, start=1):
        current = [row] + [0] * len(wanted)
        for column, wanted_character in enumerate(wanted, start=1):
            cost = 0 if found_character == wanted_character else 1
            current[column] = min(
                previous[column] + 1, current[column - 1] + 1, previous[column - 1] + cost
            )
            if (
                before is not None
                and row > 1
                and column > 1
                and found_character == wanted[column - 2]
                and found[row - 2] == wanted_character
            ):
                current[column] = min(current[column], before[column - 2] + 1)
        if min(current) > edits:
            return False
        before, previous = previous, current
    return previous[-1] <= edits


def _snippet(text: str, words: Sequence[_Word], spans: Sequence[tuple[int, int]]) -> SearchSnippet:
    """About `SNIPPET_WORDS` words from just before the first match, with the matches'
    character spans in the excerpt."""
    if not words:
        return SearchSnippet(text[:200], ())
    first_match = min((first for first, _ in spans), default=0)
    start = max(0, first_match - _WORDS_BEFORE_MATCH)
    end = min(len(words), start + SNIPPET_WORDS)
    marked = sorted({(first, last) for first, last in spans if first >= start and last <= end})
    # Where the excerpt reaches the text's start or end, it keeps the text's own edge, so
    # `[sic]` there stays whole; elsewhere it is cut at a word and says so.
    first = 0 if start == 0 else words[start].start
    last = len(text) if end == len(words) else words[end - 1].end
    lead = "…" if start > 0 else ""
    origin = first - len(lead)
    excerpt = lead + text[first:last] + ("…" if end < len(words) else "")
    return SearchSnippet(
        excerpt,
        tuple(
            (words[first].start - origin, words[last - 1].end - origin)
            for first, last in _merged(marked)
        ),
    )


def _merged(spans: Sequence[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for first, last in spans:
        if merged and first <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], last))
        else:
            merged.append((first, last))
    return merged
