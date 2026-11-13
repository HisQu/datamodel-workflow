"""The `$search` operator MongoDB Search receives for DMW's one syntax (content.md D-16), checked
without a MongoDB: the mapping of the colleague who built v1's regest search (a phrase is
`phrase`, a fuzzy word is `text` with `fuzzy.maxEdits`, AND is `compound.must`, OR is
`compound.should` with one match required), as v1's tests checked it."""

from __future__ import annotations

import pytest

from dmw.content.search.mongo_query import SEARCH_INDEX_DEFINITION, search_operator, text_path
from dmw.content.search.query import parse_search_query

_PATH = "segments"


def _phrase(text: str) -> dict[str, object]:
    return {"phrase": {"query": text, "path": _PATH}}


def _fuzzy(word: str, edits: int) -> dict[str, object]:
    return {"text": {"query": word, "path": _PATH, "fuzzy": {"maxEdits": edits}}}


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Henricus", _phrase("Henricus")),
        ('"Henricus de Bocholdia"', _phrase("Henricus de Bocholdia")),
        (
            "Henricus de Bocholdia",
            {"compound": {"must": [_phrase("Henricus"), _phrase("de"), _phrase("Bocholdia")]}},
        ),
        (
            "Henricus OR Friderich",
            {
                "compound": {
                    "should": [_phrase("Henricus"), _phrase("Friderich")],
                    "minimumShouldMatch": 1,
                }
            },
        ),
        ("Friderich~2", _fuzzy("Friderich", 2)),
        (
            'Friderich~1 AND "Henricus"',
            {"compound": {"must": [_fuzzy("Friderich", 1), _phrase("Henricus")]}},
        ),
        (
            "Henricus Bocholdia OR Friderich",
            {
                "compound": {
                    "should": [
                        {"compound": {"must": [_phrase("Henricus"), _phrase("Bocholdia")]}},
                        _phrase("Friderich"),
                    ],
                    "minimumShouldMatch": 1,
                }
            },
        ),
    ],
)
def test_each_query_maps_to_the_search_operator_of_v1s_mapping(
    query: str, expected: dict[str, object]
) -> None:
    parsed = parse_search_query(query)
    assert parsed is not None
    assert search_operator(parsed, _PATH) == expected


def test_a_search_in_one_kind_of_segment_reads_that_kinds_texts() -> None:
    parsed = parse_search_query("Henricus")
    assert parsed is not None
    assert search_operator(parsed, text_path("head")) == {
        "phrase": {"query": "Henricus", "path": "segments_by_type.head"}
    }


def test_the_index_folds_words_as_light_mode_does() -> None:
    """D-16: standard tokenizer, lower case and ASCII folding, in the index and in queries."""
    definition = SEARCH_INDEX_DEFINITION
    analyzers = definition["analyzers"]
    assert isinstance(analyzers, list)
    (analyzer,) = analyzers
    assert definition["analyzer"] == definition["searchAnalyzer"] == analyzer["name"]
    assert analyzer["tokenizer"] == {"type": "standard"}
    assert analyzer["tokenFilters"] == [{"type": "lowercase"}, {"type": "asciiFolding"}]
