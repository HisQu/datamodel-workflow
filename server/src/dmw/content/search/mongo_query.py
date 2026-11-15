"""What MongoDB Search is asked: the index definition and the `$search` operator for a typed
query (content.md D-16; the search guide, `docs/components/content-search.md`).

Pure: no connection and no persistence import (`storage-behind-record-ports`), so
`tests/content/search/test_mongo_query.py` checks the produced JSON without a MongoDB.
The query itself is translated by the colleague's mapping, which DMW pins (`mongodbapi-search`,
`query_to_mongodb`; record R1, built provisionally): a bare word is `text` on the field's word
starts, a phrase is `phrase` and a fuzzy word `text` with `fuzzy.maxEdits`, both on its
`exact` form; AND is `compound.must`, OR `compound.should` with `minimumShouldMatch: 1`. DMW
owns the index that mapping reads and the filters around it. The adapter,
`mongo_corpus_search.py`, keeps the index up to date and runs what this module builds.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from mongodbapi_search.convert_query import query_to_mongodb

from dmw.content.search.attached import ExceptDocuments, OnlyDocuments
from dmw.content.search.ports import SearchScoring
from dmw.content.search.query import to_v1_tree

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.query import SearchQuery
    from dmw.kernel.ids import ItemId

type Document = dict[str, object]
"""A MongoDB document or operator, as the kernel's `DocumentCollection` takes it."""

_FOLDED: Final = "dmw_folded"
_WORD_STARTS: Final = "dmw_word_starts"
EXACT: Final = "exact"
"""The name of a text field's exact words, as v1's mapping names it (`multi: exact`)."""
PARTIAL_WORD_LONGEST: Final = 30
"""The longest word start the index holds; a longer bare word matches only whole words."""
_SEGMENT_TEXTS: Final = "segment_texts"
_TEXT_FIELD: Final[Document] = {
    "type": "string",
    "analyzer": _WORD_STARTS,
    "searchAnalyzer": _FOLDED,
    "multi": {EXACT: {"type": "string", "analyzer": _FOLDED}},
}
"""A text as v1's mapping reads it: the field itself matches the starts of words (a bare
word, `text`), its `exact` form whole words (phrases and fuzzy words)."""
SEARCH_INDEX_NAME: Final = "content_corpus_text"
SEARCH_INDEX_DEFINITION: Final[Document] = {
    "analyzer": _FOLDED,
    "searchAnalyzer": _FOLDED,
    "analyzers": [
        {
            "name": _FOLDED,
            "charFilters": [],
            "tokenizer": {"type": "standard"},
            "tokenFilters": [{"type": "lowercase"}, {"type": "asciiFolding"}],
        },
        {
            "name": _WORD_STARTS,
            "charFilters": [],
            "tokenizer": {"type": "standard"},
            "tokenFilters": [
                {"type": "lowercase"},
                {"type": "asciiFolding"},
                {
                    "type": "edgeGram",
                    "minGram": 1,
                    "maxGram": PARTIAL_WORD_LONGEST,
                    "termNotInBounds": "include",
                },
            ],
        },
    ],
    "typeSets": [{"name": _SEGMENT_TEXTS, "types": [_TEXT_FIELD]}],
    "mappings": {
        "dynamic": False,
        "fields": {
            "segments": _TEXT_FIELD,
            # One array of texts per segment type; types are each corpus's own.
            "segments_by_type": {"type": "document", "dynamic": {"typeSet": _SEGMENT_TEXTS}},
            "version_keys": {"type": "token"},
            # The attached-data filters name documents (`attached.py`).
            "item_id": {"type": "token"},
        },
    },
}
"""The index as MongoDB Search takes it; the adapter creates it. Words are folded like
light mode's: standard tokenizer, lower case, ASCII folding. Each text is indexed twice, as
v1's mapping reads it (`_TEXT_FIELD`): by the starts of its words, up to
`PARTIAL_WORD_LONGEST` letters, and by whole words."""


def text_path(segment_type: str | None) -> str:
    """The field a search reads: every segment's text, or only one type's."""
    return "segments" if segment_type is None else f"segments_by_type.{segment_type}"


def corpus_operator(
    query: SearchQuery,
    *,
    segment_type: str | None,
    version_keys: Iterable[str],
    restriction: DocumentRestriction | None,
    scoring: SearchScoring = SearchScoring.BM25,
) -> Document:
    """The whole `$search` operator: the query on its field, within the versions searched,
    narrowed by the attached-data filter. Filters don't score; only the query does."""
    filters: list[object] = [{"in": {"path": "version_keys", "value": list(version_keys)}}]
    compound: Document = {
        "must": [search_operator(query, text_path(segment_type), scoring)],
        "filter": filters,
    }
    match restriction:
        case OnlyDocuments(item_ids=item_ids):
            filters.append(documents_operator(item_ids))
        case ExceptDocuments(item_ids=item_ids) if item_ids:
            compound["mustNot"] = [documents_operator(item_ids)]
        case _:
            pass
    return {"compound": compound}


def search_operator(
    query: SearchQuery, path: str, scoring: SearchScoring = SearchScoring.BM25
) -> Document:
    """The query on `path`, by his mapping, with partial words; BM25 scores, or with
    `constant` his score of 1 for each matching term."""
    return query_to_mongodb(
        to_v1_tree(query),
        path=[path],
        exact_analyzer=EXACT,
        partial_words=True,
        scoring_option=None if scoring is SearchScoring.BM25 else scoring.value,
    )


def documents_operator(item_ids: frozenset[ItemId]) -> Document:
    """The documents named, by item ID."""
    return {"in": {"path": "item_id", "value": sorted(str(item_id) for item_id in item_ids)}}
