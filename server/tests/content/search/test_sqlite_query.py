"""The FTS5 expression light mode runs for DMW's one syntax (content.md D-16), checked without a
corpus: every term is a quoted string, so user input is never read as FTS5 syntax; words in
one alternative are all required, alternatives are joined by `OR`."""

from __future__ import annotations

import pytest

from dmw.content.search.query import (
    AllTerms,
    FuzzyTerm,
    PartialWord,
    PhraseTerm,
    SearchQuery,
    parse_search_query,
)
from dmw.content.search.sqlite_query import fts5_expression


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Henricus", '("Henricus"*)'),
        ('"Henricus de Bocholdia"', '("Henricus de Bocholdia")'),
        ("Henricus de Bocholdia", '("Henricus"* AND "de"* AND "Bocholdia"*)'),
        ("Henricus OR Friderich", '("Henricus"*) OR ("Friderich"*)'),
        (
            'Henricus "de Bocholdia" OR Friderich',
            '("Henricus"* AND "de Bocholdia") OR ("Friderich"*)',
        ),
        # FTS5's own operators and prefix marks stay words.
        ("NEAR NOT Henri*", '("NEAR"* AND "NOT"* AND "Henri"*)'),
        # A bare word of several pieces matches any piece's start, as MongoDB's `text` does.
        ("St.-Victor", '(("St"* OR "Victor"*))'),
        # A decomposed accent is part of its letter, not a break between pieces.
        ("FRÍED", '("FRIED"*)'),
    ],
)
def test_each_query_maps_to_quoted_fts5_strings(query: str, expected: str) -> None:
    parsed = parse_search_query(query)
    assert parsed is not None
    assert fts5_expression(parsed) == expected


def test_a_quote_inside_a_term_is_doubled_not_read_as_syntax() -> None:
    query = SearchQuery((AllTerms((PhraseTerm('a "b" c'),)),))
    assert fts5_expression(query) == '("a ""b"" c")'


def test_a_fuzzy_word_never_reaches_light_mode() -> None:
    """The operation refuses fuzzy words first (`SearchFeature.FUZZY`); the mapping fails loud."""
    with pytest.raises(TypeError):
        fts5_expression(SearchQuery((AllTerms((FuzzyTerm("Friderich", 1),)),)))


def test_a_partial_word_is_a_quoted_word_start() -> None:
    """v1's bare word (`text`) matches every word it starts; FTS5's prefix mark after the
    quotes says the same, and the word stays quoted, never read as FTS5 syntax."""
    query = SearchQuery((AllTerms((PartialWord("fried"), PhraseTerm("Sonstwo"))),))
    assert fts5_expression(query) == '("fried"* AND "Sonstwo")'
    assert fts5_expression(SearchQuery((AllTerms((PartialWord('NOT"'),)),))) == '("NOT"*)'
    # A word with no letters stays a quoted string FTS5 finds nothing for.
    assert fts5_expression(SearchQuery((AllTerms((PartialWord('"'),)),))) == '(""""*)'
