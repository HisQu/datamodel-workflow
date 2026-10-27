"""The one search syntax (content.md D-16). The parametrised cases are Simeon's v1 parser
tests, verbatim: `legacy/dmw/datamodel-workflow` at `7d072dff`,
`tests/test_regest_search_parser.py`. `_v1_tree` writes a parsed query in v1's shape."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.search.query import (
    AllTerms,
    FuzzyTerm,
    PhraseTerm,
    SearchQuery,
    parse_search_query,
)

if TYPE_CHECKING:
    from dmw.content.search.query import SearchTerm


def _v1_leaf(term: SearchTerm) -> dict[str, object]:
    if isinstance(term, FuzzyTerm):
        return {"type": "fuzzy", "value": term.word, "distance": term.maximum_edits}
    return {"type": "phrase", "value": term.text}


def _v1_group(alternative: AllTerms) -> dict[str, object]:
    if len(alternative.terms) == 1:
        return _v1_leaf(alternative.terms[0])
    return {"type": "and", "children": [_v1_leaf(term) for term in alternative.terms]}


def _v1_tree(query: SearchQuery | None) -> dict[str, object] | None:
    if query is None:
        return None
    if len(query.alternatives) == 1:
        return _v1_group(query.alternatives[0])
    return {"type": "or", "children": [_v1_group(group) for group in query.alternatives]}


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Henricus", {"type": "phrase", "value": "Henricus"}),
        ("Andreas", {"type": "phrase", "value": "Andreas"}),
        ("Ortenburg", {"type": "phrase", "value": "Ortenburg"}),
        (
            "Henricus de Bocholdia",
            {
                "type": "and",
                "children": [
                    {"type": "phrase", "value": "Henricus"},
                    {"type": "phrase", "value": "de"},
                    {"type": "phrase", "value": "Bocholdia"},
                ],
            },
        ),
        (
            "Henricus AND Bocholdia",
            {
                "type": "and",
                "children": [
                    {"type": "phrase", "value": "Henricus"},
                    {"type": "phrase", "value": "Bocholdia"},
                ],
            },
        ),
        (
            "Henricus OR Friderich",
            {
                "type": "or",
                "children": [
                    {"type": "phrase", "value": "Henricus"},
                    {"type": "phrase", "value": "Friderich"},
                ],
            },
        ),
        ('"Henricus de Bocholdia"', {"type": "phrase", "value": "Henricus de Bocholdia"}),
        (
            '"Henricus de Bocholdia"~3',
            {
                "type": "and",
                "children": [
                    {"type": "fuzzy", "value": "Henricus", "distance": 2},
                    {"type": "fuzzy", "value": "de", "distance": 2},
                    {"type": "fuzzy", "value": "Bocholdia", "distance": 2},
                ],
            },
        ),
        ("Friderich~2", {"type": "fuzzy", "value": "Friderich", "distance": 2}),
        ('"Friedrich"~2', {"type": "fuzzy", "value": "Friedrich", "distance": 2}),
        (
            'Friderich~1 AND "Henricus"',
            {
                "type": "and",
                "children": [
                    {"type": "fuzzy", "value": "Friderich", "distance": 1},
                    {"type": "phrase", "value": "Henricus"},
                ],
            },
        ),
        ("", None),
        (
            'Friderich~ and "Henrich',
            {
                "type": "and",
                "children": [
                    {"type": "fuzzy", "value": "Friderich", "distance": 2},
                    {"type": "phrase", "value": "Henrich"},
                ],
            },
        ),
    ],
)
def test_simeons_v1_parser_cases(query: str, expected: dict[str, object] | None) -> None:
    assert _v1_tree(parse_search_query(query)) == expected


def test_and_binds_tighter_than_or() -> None:
    query = parse_search_query("Henricus Bocholdia OR Friderich")

    assert query == SearchQuery(
        (
            AllTerms((PhraseTerm("Henricus"), PhraseTerm("Bocholdia"))),
            AllTerms((PhraseTerm("Friderich"),)),
        )
    )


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
    assert parse_search_query(text) == expected
