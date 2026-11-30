"""`CorpusSearch` over MongoDB Search: DMW's default engine (content.md D-16).

MongoDB Search runs `$search` in `mongot`, a Java process beside `mongod` that builds a
Lucene index from the collection's change stream. What it is asked, the index definition
and the `$search` operator, is `mongo_query.py`; this adapter keeps the projection up to
date and runs the search.

- The projection holds one record per corpus and document blob: the segments' own texts
  as an array (a phrase stays within one element, AND spans the document, as in v1), the
  same texts by segment type, and the versions that hold the blob. It holds nothing that
  is not in the repositories.
- A version is prepared ahead of its searches, in the background (`prepare`): the index is
  created or brought to today's definition, the version's new blobs are written, every blob
  it holds is marked with it, and once `mongot` counts all of them the versions collection
  records it. A search asks `unprepared` first and never waits for `mongot`.
- Beside each document record, one record per hit unit (`segment_texts.IndexedUnit`, #218):
  its own texts as `segments`, its context's as `context`, its `unit_type` and `unit_path`,
  and in `unit_segments` where it and its context lie, for the label filters.
  A document search leaves the unit records out (`mongo_query.corpus_operator`).
- Records carry the projection's format (`_FORMAT`). A version prepared for an older format
  is prepared again: its blobs' records are written anew, keeping the versions that hold them.
- What is prepared survives a restart: the versions collection says which versions, and
  `mongot` says whether the index serves today's definition. A new definition makes every
  version unprepared until `mongot` has rebuilt the index from the records, which stay.
- One index serves every corpus, so several corpora share one BM25 ranking.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, final

from dmw.content.search.attached import ItemSegment
from dmw.content.search.mongo_query import (
    SEARCH_INDEX_DEFINITION,
    SEARCH_INDEX_NAME,
    corpus_operator,
)
from dmw.content.search.ports import (
    DocumentMatch,
    SearchEngineDescription,
    SearchFeature,
    SearchScoring,
)
from dmw.content.search.segment_texts import indexed_texts, indexed_units
from dmw.kernel.config import SearchEngine
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.persistence.documents import SEARCH_SCORE_FIELD, SearchIndexDefinition
from dmw.kernel.refs import GitObjectId, SegmentPath, VersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from dmw.content.search.attached import DocumentRestriction
    from dmw.content.search.ports import IndexedDocument, SearchedCorpus
    from dmw.content.search.query import SearchQuery
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.refs import CollectionVersionRef

DOCUMENTS_COLLECTION: Final = "content_search_documents"
SEARCH_INDEX: Final = SearchIndexDefinition(
    name=SEARCH_INDEX_NAME, definition=SEARCH_INDEX_DEFINITION
)
VERSIONS_COLLECTION: Final = "content_search_versions"
_BATCH: Final = 500
_POLL_SECONDS: Final = 0.2
_ASKED_AT_ONCE_SECONDS: Final = 2.0
"""How long a search asks `mongot` whether the index serves (SG-8: nobody waits for it)."""
_DESCRIPTION: Final = SearchEngineDescription(
    SearchEngine.MONGODB_SEARCH, frozenset({SearchFeature.FUZZY})
)
_MATCH_FIELDS: Final = (
    "collection_id",
    "blob",
    "item_id",
    "document_key",
    "version_keys",
    "unit_path",
)
_FORMAT: Final = 3
"""The projection's format: 2 added the unit records, 3 their `unit_segments`. Kept in each
document record and in the versions collection's IDs, so an older version is prepared again,
never half read."""


@final
class MongoCorpusSearch:
    """`CorpusSearch` over MongoDB Search, through the kernel's document collections."""

    __slots__ = (
        "_documents",
        "_index_serves",
        "_prepared_keys",
        "_ready_timeout_seconds",
        "_versions",
    )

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
        # What `mongot` and the versions collection said yes to; neither ever turns back to no
        # while this server runs, which serves one index definition.
        self._index_serves = False
        self._prepared_keys: set[str] = set()

    @property
    def description(self) -> SearchEngineDescription:
        return _DESCRIPTION

    async def search(  # noqa: PLR0913 - the corpora, the query, and how it is narrowed and scored
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        limit: int,
        offset: int = 0,
        unit_type: str | None = None,
        restriction: DocumentRestriction | None = None,
        scoring: SearchScoring = SearchScoring.BM25,
    ) -> list[DocumentMatch]:
        selected = {_version_key(corpus.version): corpus.version for corpus in corpora}
        operator = corpus_operator(
            query,
            segment_type=segment_type,
            version_keys=selected,
            restriction=restriction,
            scoring=scoring,
            unit_type=unit_type,
        )
        found = await self._documents.search(
            SEARCH_INDEX.name, operator, offset=offset, limit=limit, fields=_MATCH_FIELDS
        )
        return [_match(record, selected) for record in found]

    async def count(
        self,
        corpora: Sequence[SearchedCorpus],
        query: SearchQuery,
        *,
        segment_type: str | None,
        unit_type: str | None = None,
        restriction: DocumentRestriction | None = None,
    ) -> int:
        selected = {_version_key(corpus.version): corpus.version for corpus in corpora}
        operator = corpus_operator(
            query,
            segment_type=segment_type,
            version_keys=selected,
            restriction=restriction,
            unit_type=unit_type,
        )
        return await self._documents.search_count(SEARCH_INDEX.name, operator)

    async def unprepared(
        self, versions: Sequence[CollectionVersionRef]
    ) -> frozenset[CollectionVersionRef]:
        if not await self._serves_at_once():
            return frozenset(versions)
        unknown = {_prepared_id(version): version for version in versions}
        for key in self._prepared_keys.intersection(unknown):
            del unknown[key]
        if unknown:
            found = await self._versions.find_many(
                {"_id": {"$in": list(unknown)}}, sort=(), limit=None, fields=("_id",)
            )
            for record in found:
                self._prepared_keys.add(str(record["_id"]))
                unknown.pop(str(record["_id"]), None)
        return frozenset(unknown.values())

    async def prepare(self, corpus: SearchedCorpus) -> None:
        if not await self._serves():
            await self._documents.ensure_search_index(SEARCH_INDEX)
            await self._wait_until(self._serves, what="the search index")
        if not await self.unprepared([corpus.version]):
            return
        await self._ensure_version(corpus)
        self._prepared_keys.add(_prepared_id(corpus.version))

    async def _serves(self) -> bool:
        """Whether `mongot` serves today's definition, READY and queryable."""
        if not self._index_serves:
            self._index_serves = await self._documents.search_index_serves(SEARCH_INDEX)
        return self._index_serves

    async def _serves_at_once(self) -> bool:
        """`_serves` for a search: `mongot` that doesn't answer within moments, or can't,
        counts as not serving, so the search answers `preparing` with its key matches at
        once and asks for the version again (SG-8)."""
        try:
            async with asyncio.timeout(_ASKED_AT_ONCE_SECONDS):
                return await self._serves()
        except TimeoutError:
            return False
        except DmwError as error:
            if error.code is not ErrorCode.DEPENDENCY_UNAVAILABLE:
                raise
            return False

    async def _ensure_version(self, corpus: SearchedCorpus) -> None:
        key = _version_key(corpus.version)
        listed = await asyncio.to_thread(corpus.documents)
        collection_id = str(corpus.version.collection_id)
        records_by_blob: dict[str, int] = {}  # a document record's ID: its records, units included
        for start in range(0, len(listed), _BATCH):
            batch = listed[start : start + _BATCH]
            ids = list(
                dict.fromkeys(_record_id(collection_id, document.blob) for document in batch)
            )
            known = {
                str(record["_id"]): record
                for record in await self._documents.find_many(
                    {"_id": {"$in": ids}},
                    sort=(),
                    limit=None,
                    fields=("_id", "format", "units", "version_keys"),
                )
            }
            # An older format's record is written anew, keeping the versions that hold it.
            outdated = {
                record_id: record
                for record_id, record in known.items()
                if record.get("format") != _FORMAT
            }
            new = [
                document
                for document in batch
                if _record_id(collection_id, document.blob) not in known
                or _record_id(collection_id, document.blob) in outdated
            ]
            written = await asyncio.to_thread(_records, collection_id, new, outdated)
            # A blob's units go first and its document record last, the mark that all of it is
            # written: a write stopped part way leaves no current document record, so the next
            # preparation writes the blob again, its stray units first removed. Preparations
            # run one at a time (`version_preparation.py`).
            rewritten = list(dict.fromkeys(str(record["document_record"]) for record in written))
            await self._documents.delete_many(
                {"document_record": {"$in": rewritten}, "unit_path": {"$exists": True}}
            )
            await self._documents.insert_many([each for each in written if "unit_path" in each])
            if outdated:
                await self._documents.delete_many({"_id": {"$in": list(outdated)}})
            await self._documents.insert_many([each for each in written if "unit_path" not in each])
            await self._documents.update_many(
                {"document_record": {"$in": ids}}, {"$addToSet": {"version_keys": key}}
            )
            for record in written:
                if "unit_path" not in record:
                    records_by_blob[str(record["_id"])] = 1 + int(str(record["units"]))
            for record_id, record in known.items():
                if record_id not in outdated:
                    records_by_blob[record_id] = 1 + int(str(record.get("units", 0)))
        expected = sum(records_by_blob.values())
        visible: Document = {"in": {"path": "version_keys", "value": [key]}}

        async def all_visible() -> bool:
            return await self._documents.search_count(SEARCH_INDEX.name, visible) >= expected

        await self._wait_until(all_visible, what=f"corpus version {corpus.version}")
        # A duplicate is a second preparation of the same version that ended first.
        await self._versions.insert_one({"_id": _prepared_id(corpus.version), "records": expected})

    async def _wait_until(self, ready: _Check, *, what: str) -> None:
        """Poll `ready` until it says yes; the timeout also stops a check that hangs."""
        try:
            async with asyncio.timeout(self._ready_timeout_seconds):
                # Polled: mongot offers nothing to await.
                while True:
                    if await ready():
                        return
                    await asyncio.sleep(_POLL_SECONDS)
        except TimeoutError:
            raise DmwError(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                f"MongoDB Search did not make {what} searchable in time.",
                details={
                    "dependency": "mongot",
                    "setting": "content.search_ready_timeout_seconds",
                },
            ) from None


type _Check = Callable[[], Awaitable[bool]]


def _records(
    collection_id: str, documents: Sequence[IndexedDocument], outdated: Mapping[str, Document]
) -> list[Document]:
    """The projection records of documents not yet indexed for this corpus in this format: a
    document record, then one per unit. A rewritten record keeps the versions holding it."""
    records: list[Document] = []
    for indexed in documents:
        document = indexed.read()
        texts = indexed_texts(document)
        units = [unit for unit in indexed_units(document) if unit.texts or unit.context_texts]
        record_id = _record_id(collection_id, indexed.blob)
        held = outdated.get(record_id, {}).get("version_keys", [])
        common: Document = {
            "collection_id": collection_id,
            "blob": str(indexed.blob),
            "item_id": str(document.item_id),
            "document_key": document.key,
            "document_record": record_id,
            "version_keys": list(held) if isinstance(held, list) else [],
        }
        records.append(
            {
                "_id": record_id,
                **common,
                "format": _FORMAT,
                "units": len(units),
                "segments": list(texts.texts),
                "segments_by_type": {
                    segment_type: list(typed) for segment_type, typed in texts.texts_by_type.items()
                },
            }
        )
        records.extend(
            {
                "_id": f"{record_id}#{unit.segment_path}",
                **common,
                "unit_type": unit.segment_type,
                "unit_path": str(unit.segment_path),
                "unit_segments": [
                    str(ItemSegment(document.item_id, path))
                    for path in (unit.segment_path, unit.context_path)
                    if path is not None
                ],
                "segments": list(unit.texts),
                "context": list(unit.context_texts),
            }
            for unit in units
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
        unit_path=SegmentPath.parse(str(unit_path))
        if (unit_path := record.get("unit_path"))
        else None,
    )


def _version_key(version: CollectionVersionRef) -> str:
    return str(version)


def _prepared_id(version: CollectionVersionRef) -> str:
    """The versions collection's ID for a version prepared in today's format."""
    return f"{_version_key(version)}@{_FORMAT}"


def _record_id(collection_id: str, blob: GitObjectId) -> str:
    return f"{collection_id}/{blob}"
