"""What MongoDB Search is asked: the index definition and the `$search` operator for a typed
query (content.md D-16; the search guide, `docs/components/content-search.md`).

Pure: no connection and no persistence import (`storage-behind-record-ports`), so
`tests/content/search/test_mongo_query.py` checks the produced JSON without a MongoDB.
The query itself is translated by v1's mapping, carried over beside this module
(`mongo_convert_query.py`, `query_to_mongodb`; CO-12): a bare word is `text` on the field's word
starts, a phrase is `phrase` and a fuzzy word `text` with `fuzzy.maxEdits`, both on its
`exact` form; AND is `compound.must`, OR `compound.should` with `minimumShouldMatch: 1`. DMW
owns the index that mapping reads and the filters around it. The adapter,
`mongo_corpus_search.py`, keeps the index up to date and runs what this module builds.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.search.attached import ExceptDocuments, OnlyDocuments
from dmw.content.search.mongo_convert_query import query_to_mongodb
from dmw.content.search.ports import SearchScoring
from dmw.content.search.query import to_v1_tree

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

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
PROJECTION_FORMAT: Final = 3
"""The projection's format: 2 added the unit records, 3 their `unit_segments`. Kept in every
record, indexed, and in the versions collection's IDs, so an older version is prepared again,
never half read, and an older record the index still holds is never counted or found."""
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
            # A hit unit's record (#218): its type, the texts of its context, and where it
            # and its context lie, for the label filters (`attached.ItemSegment`).
            "unit_type": {"type": "token"},
            "unit_segments": {"type": "token"},
            "context": _TEXT_FIELD,
            "version_keys": {"type": "token"},
            "format": {"type": "number"},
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


def corpus_operator(  # noqa: PLR0913 - the query, its unit, and how it is narrowed and scored
    query: SearchQuery,
    *,
    segment_type: str | None,
    version_keys: Iterable[str],
    restriction: DocumentRestriction | None,
    scoring: SearchScoring = SearchScoring.BM25,
    unit_type: str | None = None,
) -> Document:
    """The whole `$search` operator: the query on its field, within the versions searched,
    narrowed by the attached-data filter. Filters don't score; only the query does. A unit
    is left by a label only where the unit or its context lies in a segment it marks.

    Document records hold no `unit_type`; a unit's record does (`segment_texts.IndexedUnit`).
    A unit matches when the query holds over its own texts and its context together, each
    phrase within one text; the query on its own texts alone scores again, so a unit whose
    own text matches tends to rank above one that matches only in its context (R-6)."""
    filters: list[object] = [in_versions(version_keys)]
    excluded: list[object] = []
    compound: Document = {"filter": filters}
    if unit_type is None:
        compound["must"] = [search_operator(query, text_path(segment_type), scoring)]
        excluded.append({"exists": {"path": "unit_type"}})
    else:
        compound["must"] = [_on_paths(query, ("segments", "context"), scoring)]
        compound["should"] = [search_operator(query, "segments", scoring)]
        filters.append({"in": {"path": "unit_type", "value": [unit_type]}})
    match restriction:
        case OnlyDocuments(item_ids=item_ids, labelled_segments=labelled):
            filters.append(documents_operator(item_ids))
            if unit_type is not None:
                filters.extend(
                    {"in": {"path": "unit_segments", "value": sorted(map(str, segments))}}
                    for segments in labelled
                )
        case ExceptDocuments(item_ids=item_ids) if item_ids:
            excluded.append(documents_operator(item_ids))
        case _:
            pass
    if excluded:
        compound["mustNot"] = excluded
    return {"compound": compound}


def in_versions(version_keys: Iterable[str]) -> Document:
    """The records of today's format the versions hold."""
    return {
        "compound": {
            "filter": [
                {"in": {"path": "version_keys", "value": list(version_keys)}},
                {"equals": {"path": "format", "value": PROJECTION_FORMAT}},
            ]
        }
    }


def search_operator(
    query: SearchQuery, path: str, scoring: SearchScoring = SearchScoring.BM25
) -> Document:
    """The query on `path`, by his mapping, with partial words; BM25 scores, or with
    `constant` his score of 1 for each matching term."""
    return _on_paths(query, (path,), scoring)


def _on_paths(query: SearchQuery, paths: Sequence[str], scoring: SearchScoring) -> Document:
    """The query on `paths`: each word in any of them, each phrase within one text."""
    return query_to_mongodb(
        to_v1_tree(query),
        path=list(paths),
        exact_analyzer=EXACT,
        partial_words=True,
        scoring_option=None if scoring is SearchScoring.BM25 else scoring.value,
    )


def documents_operator(item_ids: frozenset[ItemId]) -> Document:
    """The documents named, by item ID."""
    return {"in": {"path": "item_id", "value": sorted(str(item_id) for item_id in item_ids)}}
