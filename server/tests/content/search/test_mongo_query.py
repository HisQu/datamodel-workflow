"""What MongoDB Search is asked for DMW's one syntax (content.md D-16), checked without a
MongoDB: v1's mapping (`mongo_convert_query.py`, whose own tests check its output) on
DMW's fields, with partial words, and the index both its paths read."""

from __future__ import annotations

from dmw.content.search.mongo_query import (
    EXACT,
    PARTIAL_WORD_LONGEST,
    SEARCH_INDEX_DEFINITION,
    corpus_operator,
    search_operator,
    text_path,
)
from dmw.content.search.ports import SearchScoring
from dmw.content.search.query import parse_search_query


def test_his_mapping_reads_bare_words_as_word_starts_and_the_rest_as_whole_words() -> None:
    query = parse_search_query('fried "in Sonstwo" Erdcht~1')
    assert query is not None
    path = text_path("head")
    exact = [{"value": "segments_by_type.head", "multi": EXACT}]

    assert search_operator(query, path) == {
        "compound": {
            "must": [
                {"text": {"query": "fried", "path": ["segments_by_type.head"]}},
                {"phrase": {"query": "in Sonstwo", "path": exact, "slop": 0}},
                {"text": {"query": "Erdcht", "path": exact, "fuzzy": {"maxEdits": 1}}},
            ]
        }
    }


def test_constant_scoring_is_his_scoring_option() -> None:
    """With `constant`, his mapping gives each term a score of 1; BM25 adds no score."""
    query = parse_search_query("fried")
    assert query is not None
    path = text_path(None)
    assert "score" not in _dict(_dict(search_operator(query, path))["text"])
    constant = search_operator(query, path, SearchScoring.CONSTANT)
    assert _dict(constant["text"])["score"] == {"constant": {"value": 1}}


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


def test_a_unit_search_reads_its_text_and_context_and_a_document_search_no_unit() -> None:
    """#218: a unit's record matches over its own text and its context, scores again on its
    own text (R-6), and only units of the kind asked; a document search leaves units out."""
    query = parse_search_query("Erdacht dispensation")
    assert query is not None
    unit = corpus_operator(
        query, segment_type=None, version_keys=["v"], restriction=None, unit_type="subentry"
    )["compound"]
    document = corpus_operator(query, segment_type=None, version_keys=["v"], restriction=None)[
        "compound"
    ]

    assert isinstance(unit, dict)
    assert isinstance(document, dict)
    assert "context" in str(unit["must"])
    assert unit["should"] == [search_operator(query, "segments")]
    assert {"in": {"path": "unit_type", "value": ["subentry"]}} in unit["filter"]
    assert "mustNot" not in unit
    assert document["mustNot"] == [{"exists": {"path": "unit_type"}}]
    assert "context" not in str(document)
