"""The one search syntax (content.md D-16). The parametrised cases are v1's parser tests, by
the colleague who built v1's regest search: `legacy/dmw/datamodel-workflow` branch
`feature/onboarding-documentation` at `4e80eb6b1`, `tests/test_regest_search_parser.py`.
`_v1_tree` writes a parsed query in v1's shape. v1 changed after `7d072dff`, where these
cases were first taken: a bare word became `text`, a partial word (inventory S-4). v2 has not
taken that yet (design RS-7), so those cases (`_v1_now_text`) keep `7d072dff`'s `phrase`."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.search.query import (
    AllTerms,
    FuzzyTerm,
    PartialWord,
    PhraseTerm,
    SearchQuery,
    parse_search_query,
)

if TYPE_CHECKING:
    from dmw.content.search.query import SearchTerm


def _v1_leaf(term: SearchTerm) -> dict[str, object]:
    match term:
        case FuzzyTerm(word=word, maximum_edits=edits):
            return {"type": "fuzzy", "value": word, "distance": edits}
        case PartialWord(word=word):
            return {"type": "text", "value": word}
        case PhraseTerm(text=text):
            return {"type": "phrase", "value": text}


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


def _v1_now_text(query: str, expected: dict[str, object]) -> object:
    """A case whose bare words v1 now reads as partial `text`; v2 still reads a phrase."""
    return pytest.param(query, expected, id=f"v1-now-text:{query}")


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        _v1_now_text("Henricus", {"type": "phrase", "value": "Henricus"}),
        _v1_now_text("Andreas", {"type": "phrase", "value": "Andreas"}),
        _v1_now_text("Ortenburg", {"type": "phrase", "value": "Ortenburg"}),
        _v1_now_text(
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
        _v1_now_text(
            "Henricus AND Bocholdia",
            {
                "type": "and",
                "children": [
                    {"type": "phrase", "value": "Henricus"},
                    {"type": "phrase", "value": "Bocholdia"},
                ],
            },
        ),
        _v1_now_text(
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
        _v1_now_text(
            'Johannes AND "Johannes"',
            {
                "type": "and",
                "children": [
                    {"type": "phrase", "value": "Johannes"},
                    {"type": "phrase", "value": "Johannes"},
                ],
            },
        ),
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
        _v1_now_text(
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
def test_v1s_parser_cases(query: str, expected: dict[str, object] | None) -> None:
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
