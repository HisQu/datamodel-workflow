"""`CorpusSearch` over MongoDB Search: DMW's default engine (content.md D-16).

MongoDB Search runs `$search` in `mongot`, a Java process beside `mongod` that builds a
Lucene index from the collection's change stream. This is Simeon's v1 search
(`HisQu/MongoDBAPI` `feature/regest_search`, `convert.py` `query_to_mongodb`), carried
into the port: a phrase is `phrase`, a fuzzy word is `text` with `fuzzy.maxEdits`, AND is
`compound.must` and OR is `compound.should` with `minimumShouldMatch: 1`. Later changes
to the engine are Simeon's.

- The projection holds one record per corpus and document blob: the segments' own texts
  as an array (a phrase stays within one element, AND spans the document, as in v1), the
  same texts by segment type, and the versions that hold the blob. It holds nothing that
  is not in the repositories.
- A version is indexed on its first search. Its new blobs are written, every blob it
  holds is marked with it, and the search waits until `mongot` counts all of them.
- One index serves every corpus, so several corpora share one BM25 ranking.
- Words are folded like light mode's: standard tokenizer, lower case, ASCII folding.
"""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Final, final

from dmw.content.search.attached import ExceptDocuments, OnlyDocuments
from dmw.content.search.ports import DocumentMatch, SearchEngineDescription, SearchFeature
from dmw.content.search.query import FuzzyTerm
from dmw.content.search.segment_texts import own_segment_texts
from dmw.kernel.config import SearchEngine
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.documents import SEARCH_SCORE_FIELD, SearchIndexDefinition
from dmw.kernel.refs import GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import IndexedDocument, SearchedCorpus
    from dmw.content.search.query import AllTerms, SearchQuery, SearchTerm
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.refs import CollectionVersionRef

DOCUMENTS_COLLECTION: Final = "content_search_documents"
VERSIONS_COLLECTION: Final = "content_search_versions"
_ANALYZER: Final = "dmw_folded"
SEARCH_INDEX: Final = SearchIndexDefinition(
    name="content_corpus_text",
    definition={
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
    },
)
_BATCH: Final = 500
_POLL_SECONDS: Final = 0.2
_DESCRIPTION: Final = SearchEngineDescription(
    SearchEngine.MONGODB_SEARCH, frozenset({SearchFeature.FUZZY})
)
_MATCH_FIELDS: Final = ("collection_id", "blob", "item_id", "document_key", "version_keys")


@final
class MongoCorpusSearch:
    """`CorpusSearch` over MongoDB Search, through the kernel's document collections."""

    __slots__ = ("_documents", "_index_ready", "_ready_timeout_seconds", "_versions")

    def __init__(
        self,
        documents: DocumentCollection,
        versions: DocumentCollection,
        *,
        ready_timeout_seconds: float,
    ) -> None:
        self._documents = documents
        self._versions = versions
        self._ready_timeout_seconds = ready_timeout_seconds
        self._index_ready = False

    @property
    def description(self) -> SearchEngineDescription:
        return _DESCRIPTION

    async def search(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        limit: int,
        restriction: DocumentRestriction | None = None,
    ) -> list[DocumentMatch]:
        await self._ensure_index()
        for corpus in corpora:
            await self._ensure_version(corpus)
        selected = {_version_key(corpus.version): corpus.version for corpus in corpora}
        path = "segments" if segment_type is None else f"segments_by_type.{segment_type}"
        filters: list[object] = [{"in": {"path": "version_keys", "value": list(selected)}}]
        compound: Document = {"must": [_query_operator(query, path)], "filter": filters}
        match restriction:
            case OnlyDocuments(item_ids=item_ids):
                filters.append(_documents_operator(item_ids))
            case ExceptDocuments(item_ids=item_ids) if item_ids:
                compound["mustNot"] = [_documents_operator(item_ids)]
            case _:
                pass
        operator: Document = {"compound": compound}
        found = await self._documents.search(
            SEARCH_INDEX.name, operator, limit=limit, fields=_MATCH_FIELDS
        )
        return [_match(record, selected) for record in found]

    async def _ensure_index(self) -> None:
        if self._index_ready:
            return
        await self._documents.ensure_search_index(SEARCH_INDEX)
        await self._wait_until(
            lambda: self._documents.search_index_queryable(SEARCH_INDEX.name),
            what="the search index",
        )
        self._index_ready = True

    async def _ensure_version(self, corpus: SearchedCorpus) -> None:
        key = _version_key(corpus.version)
        if await self._versions.find_one({"_id": key}) is not None:
            return
        listed = await asyncio.to_thread(corpus.documents)
        collection_id = str(corpus.version.collection_id)
        for start in range(0, len(listed), _BATCH):
            batch = listed[start : start + _BATCH]
            ids = [_record_id(collection_id, document.blob) for document in batch]
            known = {
                record["_id"]
                for record in await self._documents.find_many(
                    {"_id": {"$in": ids}}, sort=(), limit=None, fields=("_id",)
                )
            }
            new = [
                document
                for document in batch
                if _record_id(collection_id, document.blob) not in known
            ]
            await self._documents.insert_many(await asyncio.to_thread(_records, collection_id, new))
            await self._documents.update_many(
                {"_id": {"$in": ids}}, {"$addToSet": {"version_keys": key}}
            )
        expected = len({document.blob for document in listed})  # one record per blob
        visible: Document = {"in": {"path": "version_keys", "value": [key]}}

        async def all_visible() -> bool:
            return await self._documents.search_count(SEARCH_INDEX.name, visible) >= expected

        await self._wait_until(all_visible, what=f"corpus version {corpus.version}")
        await self._versions.insert_one({"_id": key, "documents": expected})

    async def _wait_until(self, ready: _Check, *, what: str) -> None:
        deadline = time.monotonic() + self._ready_timeout_seconds
        while not await ready():
            if time.monotonic() > deadline:
                raise DmwError(
                    ErrorCode.DEPENDENCY_UNAVAILABLE,
                    f"MongoDB Search did not make {what} searchable in time.",
                    details={
                        "dependency": "mongot",
                        "setting": "content.search_ready_timeout_seconds",
                    },
                )
            await asyncio.sleep(_POLL_SECONDS)


type _Check = Callable[[], Awaitable[bool]]


def _query_operator(query: SearchQuery, path: str) -> Document:
    """Simeon's mapping: one child stands alone, several are a compound."""
    alternatives = [_all_terms(alternative, path) for alternative in query.alternatives]
    if len(alternatives) == 1:
        return alternatives[0]
    return {"compound": {"should": alternatives, "minimumShouldMatch": 1}}


def _documents_operator(item_ids: frozenset[ItemId]) -> Document:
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


def _records(collection_id: str, documents: Sequence[IndexedDocument]) -> list[Document]:
    """The projection records of documents not yet indexed for this corpus."""
    records: list[Document] = []
    for indexed in documents:
        document = indexed.read()
        segments = list(own_segment_texts(document))
        by_type: dict[str, list[str]] = {}
        for segment in segments:
            by_type.setdefault(segment.segment_type, []).append(segment.text)
        records.append(
            {
                "_id": _record_id(collection_id, indexed.blob),
                "collection_id": collection_id,
                "blob": str(indexed.blob),
                "item_id": str(document.item_id),
                "document_key": document.key,
                "segments": [segment.text for segment in segments],
                "segments_by_type": by_type,
                "version_keys": [],
            }
        )
    return records


def _match(record: Document, selected: dict[str, CollectionVersionRef]) -> DocumentMatch:
    keys = record["version_keys"]
    version = next(selected[key] for key in selected if isinstance(keys, list) and key in keys)
    score = record[SEARCH_SCORE_FIELD]
    return DocumentMatch(
        corpus_version=version,
        document=VersionRef(
            item_id=ItemId.parse(str(record["item_id"])),
            version=GitObjectId(str(record["blob"])),
        ),
        document_key=str(record["document_key"]),
        score=float(score) if isinstance(score, (int, float)) else 0.0,
    )


def _version_key(version: CollectionVersionRef) -> str:
    return str(version)


def _record_id(collection_id: str, blob: GitObjectId) -> str:
    return f"{collection_id}/{blob}"
