"""DMW's typed view of the regest search language (content.md D-16). The language's own cases
are his package's (`mongodbapi-search`, `tests/test_regest_search_parser.py`); these cases
state what DMW reads from his tree, and the two leaves it reads as v2 did before."""

from __future__ import annotations

import pytest
from mongodbapi_search.regest_search_parser import parse_regest_search_query

from dmw.content.search.query import (
    AllTerms,
    FuzzyTerm,
    PartialWord,
    PhraseTerm,
    SearchQuery,
    parse_search_query,
    to_v1_tree,
)


def test_bare_words_are_partial_quoted_words_whole_and_and_binds_tighter_than_or() -> None:
    query = parse_search_query('Henricus "de Bocholdia" OR Friderich~1')

    assert query == SearchQuery(
        (
            AllTerms((PartialWord("Henricus"), PhraseTerm("de Bocholdia"))),
            AllTerms((FuzzyTerm("Friderich", 1),)),
        )
    )


@pytest.mark.parametrize(
    "text",
    ["Henricus", '"Henricus de Bocholdia"', "Friderich~2 Henricus", "a OR b c", '"a b"~1'],
)
def test_his_mapping_receives_the_tree_his_parser_made(text: str) -> None:
    query = parse_search_query(text)
    assert query is not None
    assert to_v1_tree(query) == parse_regest_search_query(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("   ", None),
        ('""', None),
        ("~2", None),
        ("Henricus~0", SearchQuery((AllTerms((PhraseTerm("Henricus"),)),))),
    ],
)
def test_input_without_a_searchable_term(text: str, expected: SearchQuery | None) -> None:
    """MongoDB Search can't run an empty phrase or zero edits: no term, and the whole word."""
    assert parse_search_query(text) == expected
