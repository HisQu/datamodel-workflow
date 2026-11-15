"""The `$search` operator MongoDB Search receives for DMW's one syntax (content.md D-16), checked
without a MongoDB: the mapping of the colleague who built v1's regest search (a phrase is
`phrase`, a fuzzy word is `text` with `fuzzy.maxEdits`, AND is `compound.must`, OR is
`compound.should` with one match required), as v1's tests checked it."""

from __future__ import annotations

import pytest

from dmw.content.search.mongo_query import (
    EXACT,
    PARTIAL_WORD_LONGEST,
    SEARCH_INDEX_DEFINITION,
    search_operator,
    text_path,
)
from dmw.content.search.query import parse_search_query

_PATH = "segments"
_EXACT_PATH = {"value": _PATH, "multi": EXACT}


def _phrase(text: str) -> dict[str, object]:
    return {"phrase": {"query": text, "path": _EXACT_PATH}}


def _fuzzy(word: str, edits: int) -> dict[str, object]:
    return {"text": {"query": word, "path": _EXACT_PATH, "fuzzy": {"maxEdits": edits}}}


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
        "phrase": {"query": "Henricus", "path": {"value": "segments_by_type.head", "multi": EXACT}}
    }


def _dict(value: object) -> dict[str, object]:
    assert isinstance(value, dict)
    return value


def _list(value: object) -> list[object]:
    assert isinstance(value, list)
    return value


def _analyzer(name: object) -> dict[str, object]:
    analyzers = map(_dict, _list(SEARCH_INDEX_DEFINITION["analyzers"]))
    (found,) = (analyzer for analyzer in analyzers if analyzer["name"] == name)
    return found


def _last_filter(analyzer: dict[str, object]) -> dict[str, object]:
    return _dict(_list(analyzer["tokenFilters"])[-1])


def _text_fields() -> list[dict[str, object]]:
    """Every text a search reads: all segments, and each segment type's (`typeSets`)."""
    fields = _dict(_dict(SEARCH_INDEX_DEFINITION["mappings"])["fields"])
    (type_set,) = map(_dict, _list(SEARCH_INDEX_DEFINITION["typeSets"]))
    assert _dict(fields["segments_by_type"])["dynamic"] == {"typeSet": type_set["name"]}
    return [_dict(fields["segments"]), *map(_dict, _list(type_set["types"]))]


def test_the_index_folds_words_as_light_mode_does() -> None:
    """D-16: standard tokenizer, lower case and ASCII folding, in the index and in queries."""
    for field in _text_fields():
        exact = _dict(_dict(field["multi"])[EXACT])
        for analyzer_name in (field["searchAnalyzer"], exact["analyzer"]):
            analyzer = _analyzer(analyzer_name)
            assert analyzer["tokenizer"] == {"type": "standard"}
            assert analyzer["tokenFilters"] == [{"type": "lowercase"}, {"type": "asciiFolding"}]


def test_each_text_serves_v1s_partial_and_exact_paths() -> None:
    """v1's mapping reads a bare word on the field itself (the starts of words) and phrases
    and fuzzy words on its `exact` form (`convert_query.py`, `d5b1e248`)."""
    for field in _text_fields():
        assert _last_filter(_analyzer(field["analyzer"])) == {
            "type": "edgeGram",
            "minGram": 1,
            "maxGram": PARTIAL_WORD_LONGEST,
            "termNotInBounds": "include",
        }
