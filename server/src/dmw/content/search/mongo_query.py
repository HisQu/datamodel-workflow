"""What MongoDB Search is asked: the index definition and the `$search` operator for a typed
query (content.md D-16; the search guide, `docs/components/content-search.md`).

Pure: no connection and no persistence import (`storage-behind-record-ports`), so
`tests/content/search/test_mongo_query.py` checks the produced JSON without a MongoDB.
This is v1's regest search mapping (`HisQu/MongoDBAPI` `feature/regest_search`,
`convert.py` `query_to_mongodb`): a phrase is `phrase`, a fuzzy
word is `text` with `fuzzy.maxEdits`, AND is `compound.must` and OR is `compound.should`
with `minimumShouldMatch: 1`. The adapter, `mongo_corpus_search.py`, keeps the index
up to date and runs what this module builds.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.search.attached import ExceptDocuments, OnlyDocuments
from dmw.content.search.query import FuzzyTerm

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.query import AllTerms, SearchQuery, SearchTerm
    from dmw.kernel.ids import ItemId

type Document = dict[str, object]
"""A MongoDB document or operator, as the kernel's `DocumentCollection` takes it."""

_ANALYZER: Final = "dmw_folded"
SEARCH_INDEX_NAME: Final = "content_corpus_text"
SEARCH_INDEX_DEFINITION: Final[Document] = {
    "analyzer": _ANALYZER,
    "searchAnalyzer": _ANALYZER,
    "analyzers": [
        {
            "name": _ANALYZER,
            "charFilters": [],
            "tokenizer": {"type": "standard"},
            "tokenFilters": [{"type": "lowercase"}, {"type": "asciiFolding"}],
        }
    ],
    "mappings": {
        "dynamic": False,
        "fields": {
            "segments": {"type": "string", "analyzer": _ANALYZER},
            # One array of texts per segment type; types are each corpus's own.
            "segments_by_type": {"type": "document", "dynamic": True},
            "version_keys": {"type": "token"},
            # The attached-data filters name documents (`attached.py`).
            "item_id": {"type": "token"},
        },
    },
}
"""The index as MongoDB Search takes it; the adapter creates it. Words are folded like
light mode's: standard tokenizer, lower case, ASCII folding."""


def text_path(segment_type: str | None) -> str:
    """The field a search reads: every segment's text, or only one type's."""
    return "segments" if segment_type is None else f"segments_by_type.{segment_type}"


def corpus_operator(
    query: SearchQuery,
    *,
    segment_type: str | None,
    version_keys: Iterable[str],
    restriction: DocumentRestriction | None,
) -> Document:
    """The whole `$search` operator: the query on its field, within the versions searched,
    narrowed by the attached-data filter. Filters don't score; only the query does."""
    filters: list[object] = [{"in": {"path": "version_keys", "value": list(version_keys)}}]
    compound: Document = {
        "must": [search_operator(query, text_path(segment_type))],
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


def search_operator(query: SearchQuery, path: str) -> Document:
    """The query on `path`: one child stands alone, several are a compound."""
    alternatives = [_all_terms(alternative, path) for alternative in query.alternatives]
    if len(alternatives) == 1:
        return alternatives[0]
    return {"compound": {"should": alternatives, "minimumShouldMatch": 1}}


def documents_operator(item_ids: frozenset[ItemId]) -> Document:
    """The documents named, by item ID."""
    return {"in": {"path": "item_id", "value": sorted(str(item_id) for item_id in item_ids)}}


def _all_terms(alternative: AllTerms, path: str) -> Document:
    terms = [_term(term, path) for term in alternative.terms]
    return terms[0] if len(terms) == 1 else {"compound": {"must": terms}}


def _term(term: SearchTerm, path: str) -> Document:
    if isinstance(term, FuzzyTerm):
        return {
            "text": {"query": term.word, "path": path, "fuzzy": {"maxEdits": term.maximum_edits}}
        }
    return {"phrase": {"query": term.text, "path": path}}
