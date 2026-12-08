"""Change-set records in `content_change_sets`, with the provenance of a corpus import a tool
step proposed."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.corpus.import_input import ImportMode
from dmw.content.corpus.seed_source import SeedSource
from dmw.content.domain.change_sets import (
    STATES_THAT_TAKE_COMMITS,
    ChangeSetErasure,
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetOrigin,
    ChangeSetRecord,
    ChangeSetState,
    KeyedCommit,
)
from dmw.content.domain.corpus_imports import (
    CorpusImportProvenance,
    ImportedSourceFile,
    SourceVersionChange,
)
from dmw.content.persistence.record_support import require_inserted
from dmw.content.persistence.review_decisions_mongo import (
    DecisionDocument,
    decision_document,
    decision_of,
)
from dmw.content.reviews.history import ReviewHistory
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.fencing import FencingToken
from dmw.kernel.ids import ChangeSetId, CollectionId, ThreadId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId, ThreadEntryRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.reviews.model import ReviewDecisionId
    from dmw.kernel.persistence.documents import Document, DocumentCollection

CHANGE_SETS_COLLECTION_NAME: Final = "content_change_sets"


class _HistoryEntryDocument(StoredDocument):
    event: ChangeSetEvent
    actor: uuid.UUID
    at: datetime
    reason: str


class _MergeDocument(StoredDocument):
    change_set_head: str
    merge_commit: str


class _KeyedCommitDocument(StoredDocument):
    client_key: str
    head: str
    author: uuid.UUID | None = None
    """Absent on a record kept before the author was."""


class _ImportedSourceFileDocument(StoredDocument):
    input: str
    path: str
    sha256: str
    size_bytes: int


class _SourceVersionChangeDocument(StoredDocument):
    source_id: str | None
    old: str | None
    new: str
    seed: SeedSource | None = None


class _CorpusImportDocument(StoredDocument):
    tool: str
    runtime: str
    environment_digest: str | None
    source_files: tuple[_ImportedSourceFileDocument, ...]
    import_sha256: str
    mode: ImportMode
    source_version: _SourceVersionChangeDocument | None = None
    """Imports before M3-1 have none."""


class _ErasingDocument(StoredDocument):
    by: uuid.UUID
    at: datetime


class _ChangeSetDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    collection_id: uuid.UUID
    title: str
    target_branch_name: str
    base_commit: str
    state: ChangeSetState
    revision: int
    opened_by: uuid.UUID
    opened_at: datetime
    merge: _MergeDocument | None
    history: tuple[_HistoryEntryDocument, ...]
    description: str = ""
    """Records written before RGC-18 have none."""
    client_key: str | None = None
    key_shared: bool = False
    last_keyed_commit: _KeyedCommitDocument | None = None
    proposal_ready: bool = True
    origin_thread_entries: tuple[str, ...] | None = None
    """Records written before M5 have no origin."""
    corpus_import: _CorpusImportDocument | None = None
    """Only on corpus change sets a tool step proposed."""
    imported_review_history: ReviewHistory | None = None
    effect_fence: int | None = None
    # Added with option A of ADR-0026; older records have none.
    pending_decisions: tuple[DecisionDocument, ...] = ()
    undelivered_outcomes: tuple[int, ...] = ()
    undelivered_answers: tuple[str, ...] = ()
    erasing: _ErasingDocument | None = None
    """Only while a scrapped change set is being erased; no record had it before."""


_OUTBOX_QUERY: Final[Document] = {
    "$or": [
        {"undelivered_outcomes": {"$gte": 0}},
        {"undelivered_answers": {"$type": "string"}},
        {"pending_decisions._id": {"$type": "binData"}},
    ]
}
"""Records with decisions to copy or Thread notices to deliver. Each part has its index, and
an empty list matches none of them."""
_NOT_PENDING_QUERY: Final[Document] = {
    "$or": [
        {"proposal_ready": {"$ne": False}},
        {"state": {"$nin": sorted(state.value for state in STATES_THAT_TAKE_COMMITS)}},
    ]
}
"""Records whose proposal is not pending (`ChangeSetRecord.proposal_pending`)."""


@final
class MongoChangeSetRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="one_proposal_per_caller_key",
            keys=(
                ("collection_id", SortDirection.ASCENDING),
                ("opened_by", SortDirection.ASCENDING),
                ("client_key", SortDirection.ASCENDING),
            ),
            unique=True,
            partial_filter={"client_key": {"$type": "string"}},
        ),
        IndexDefinition(
            name="one_proposal_per_shared_key",
            keys=(
                ("collection_id", SortDirection.ASCENDING),
                ("client_key", SortDirection.ASCENDING),
            ),
            unique=True,
            partial_filter={"key_shared": True},
        ),
        IndexDefinition(
            name="collection_opened_at",
            keys=(
                ("collection_id", SortDirection.ASCENDING),
                ("opened_at", SortDirection.DESCENDING),
            ),
        ),
        IndexDefinition(
            name="undelivered_outcomes",
            keys=(("undelivered_outcomes", SortDirection.ASCENDING),),
        ),
        IndexDefinition(
            name="undelivered_answers",
            keys=(("undelivered_answers", SortDirection.ASCENDING),),
        ),
        IndexDefinition(
            name="pending_decisions",
            keys=(("pending_decisions._id", SortDirection.ASCENDING),),
        ),
        IndexDefinition(
            name="state_opened_at",
            keys=(("state", SortDirection.ASCENDING), ("opened_at", SortDirection.ASCENDING)),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, record: ChangeSetRecord) -> None:
        document = _change_set_document(record).to_document()
        require_inserted(await self._collection.insert_one(document), "change_set")

    async def find(self, change_set_id: ChangeSetId) -> ChangeSetRecord | None:
        document = await self._collection.find_one({"_id": change_set_id.value})
        return None if document is None else _change_set_record(document)

    async def list_from_threads(self, thread_ids: Sequence[ThreadId]) -> list[ChangeSetRecord]:
        if not thread_ids:
            return []
        documents = await self._collection.find_many(
            {
                "$or": [
                    {"origin_thread_entries": {"$regex": f"^{re.escape(str(thread_id))}#"}}
                    for thread_id in thread_ids
                ]
            },
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_change_set_record(document) for document in documents]

    async def find_by_client_key(
        self, collection_id: CollectionId, actor: UserId, client_key: str
    ) -> ChangeSetRecord | None:
        document = await self._collection.find_one(
            {
                "collection_id": collection_id.value,
                "opened_by": actor.value,
                "client_key": client_key,
                "key_shared": {"$ne": True},
            }
        )
        return None if document is None else _change_set_record(document)

    async def find_by_client_key_any_author(
        self, collection_id: CollectionId, client_key: str
    ) -> ChangeSetRecord | None:
        document = await self._collection.find_one(
            {"collection_id": collection_id.value, "client_key": client_key}
        )
        return None if document is None else _change_set_record(document)

    async def find_by_shared_key(
        self, collection_id: CollectionId, client_key: str
    ) -> ChangeSetRecord | None:
        document = await self._collection.find_one(
            {"collection_id": collection_id.value, "client_key": client_key, "key_shared": True}
        )
        return None if document is None else _change_set_record(document)

    async def list_for_collection(
        self,
        collection_id: CollectionId,
        state: ChangeSetState | None,
        limit: int,
        *,
        with_pending_proposals: bool = False,
    ) -> list[ChangeSetRecord]:
        query: Document = {"collection_id": collection_id.value}
        if state is not None:
            query["state"] = state.value
        if not with_pending_proposals:
            query |= _NOT_PENDING_QUERY
        documents = await self._collection.find_many(
            query, sort=[("opened_at", SortDirection.DESCENDING)], limit=limit
        )
        return [_change_set_record(document) for document in documents]

    async def find_merged_at(
        self, collection_id: CollectionId, merge_commit: GitObjectId
    ) -> ChangeSetRecord | None:
        document = await self._collection.find_one(
            {"collection_id": collection_id.value, "merge.merge_commit": str(merge_commit)}
        )
        return None if document is None else _change_set_record(document)

    async def list_with_outbox(self, limit: int) -> list[ChangeSetRecord]:
        documents = await self._collection.find_many(
            _OUTBOX_QUERY, sort=[("opened_at", SortDirection.ASCENDING)], limit=limit
        )
        return [_change_set_record(document) for document in documents]

    async def list_open(self, limit: int) -> list[ChangeSetRecord]:
        documents = await self._collection.find_many(
            {"state": {"$in": sorted(state.value for state in STATES_THAT_TAKE_COMMITS)}},
            sort=[("opened_at", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [_change_set_record(document) for document in documents]

    async def clear_pending_decisions(
        self, change_set_id: ChangeSetId, decision_ids: Sequence[ReviewDecisionId]
    ) -> None:
        await self._collection.update_one(
            {"_id": change_set_id.value},
            {"$pull": {"pending_decisions": {"_id": {"$in": [d.value for d in decision_ids]}}}},
        )

    async def clear_delivered(
        self, change_set_id: ChangeSetId, *, outcomes: Sequence[int], answers: Sequence[str]
    ) -> None:
        await self._collection.update_one(
            {"_id": change_set_id.value},
            {
                "$pull": {
                    "undelivered_outcomes": {"$in": list(outcomes)},
                    "undelivered_answers": {"$in": list(answers)},
                }
            },
        )

    async def delete_erasing(self, change_set_id: ChangeSetId) -> bool:
        """Delete the record only while it is being erased; True if it was."""
        return await self._collection.delete_one(
            {"_id": change_set_id.value, "erasing": {"$type": "object"}}
        )

    async def replace(self, record: ChangeSetRecord) -> None:
        document = _change_set_document(record).to_document()
        del document["_id"]
        replaced = await self._collection.update_one(
            {"_id": record.change_set_id.value, "revision": record.revision - 1},
            {"$set": document},
        )
        if not replaced:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                "The change set was changed by someone else meanwhile; read it again.",
                details={"change_set_id": str(record.change_set_id)},
            )


def _change_set_document(record: ChangeSetRecord) -> _ChangeSetDocument:
    return _ChangeSetDocument(
        id=record.change_set_id.value,
        collection_id=record.collection_id.value,
        title=record.title,
        description=record.description,
        client_key=record.client_key,
        key_shared=record.key_shared,
        last_keyed_commit=(
            None
            if record.last_keyed_commit is None
            else _KeyedCommitDocument(
                client_key=record.last_keyed_commit.client_key,
                head=str(record.last_keyed_commit.head),
                author=(
                    None
                    if record.last_keyed_commit.author is None
                    else record.last_keyed_commit.author.value
                ),
            )
        ),
        proposal_ready=record.proposal_ready,
        target_branch_name=record.target_branch_name,
        base_commit=str(record.base_commit),
        state=record.state,
        revision=record.revision,
        opened_by=record.opened_by.value,
        opened_at=record.opened_at,
        merge=(
            None
            if record.merge is None
            else _MergeDocument(
                change_set_head=str(record.merge.change_set_head),
                merge_commit=str(record.merge.merge_commit),
            )
        ),
        history=tuple(
            _HistoryEntryDocument(
                event=entry.event, actor=entry.actor.value, at=entry.at, reason=entry.reason
            )
            for entry in record.history
        ),
        origin_thread_entries=(
            None
            if record.origin is None
            else tuple(str(entry) for entry in record.origin.thread_entries)
        ),
        corpus_import=_corpus_import_document(record.corpus_import),
        imported_review_history=record.imported_review_history,
        effect_fence=record.effect_fence.value if record.effect_fence is not None else None,
        pending_decisions=tuple(decision_document(d) for d in record.pending_decisions),
        undelivered_outcomes=record.undelivered_outcomes,
        undelivered_answers=record.undelivered_answers,
        erasing=(
            None
            if record.erasing is None
            else _ErasingDocument(by=record.erasing.by.value, at=record.erasing.at)
        ),
    )


def _corpus_import_document(
    provenance: CorpusImportProvenance | None,
) -> _CorpusImportDocument | None:
    if provenance is None:
        return None
    return _CorpusImportDocument(
        tool=provenance.tool,
        runtime=provenance.runtime,
        environment_digest=provenance.environment_digest,
        source_files=tuple(
            _ImportedSourceFileDocument.model_validate(source, from_attributes=True)
            for source in provenance.source_files
        ),
        import_sha256=provenance.import_sha256,
        mode=provenance.mode,
        source_version=None
        if provenance.source_version is None
        else _SourceVersionChangeDocument.model_validate(
            provenance.source_version, from_attributes=True
        ),
    )


def _corpus_import_provenance(
    stored: _CorpusImportDocument | None,
) -> CorpusImportProvenance | None:
    if stored is None:
        return None
    return CorpusImportProvenance(
        tool=stored.tool,
        runtime=stored.runtime,
        environment_digest=stored.environment_digest,
        source_files=tuple(ImportedSourceFile(**dict(source)) for source in stored.source_files),
        import_sha256=stored.import_sha256,
        mode=stored.mode,
        source_version=None
        if stored.source_version is None
        else SourceVersionChange(**dict(stored.source_version)),
    )


def _change_set_record(document: Document) -> ChangeSetRecord:
    stored = _ChangeSetDocument.from_document(document)
    return ChangeSetRecord(
        change_set_id=ChangeSetId(stored.id),
        collection_id=CollectionId(stored.collection_id),
        title=stored.title,
        description=stored.description,
        client_key=stored.client_key,
        key_shared=stored.key_shared,
        last_keyed_commit=(
            None
            if stored.last_keyed_commit is None
            else KeyedCommit(
                client_key=stored.last_keyed_commit.client_key,
                head=GitObjectId(stored.last_keyed_commit.head),
                author=(
                    None
                    if stored.last_keyed_commit.author is None
                    else UserId(stored.last_keyed_commit.author)
                ),
            )
        ),
        proposal_ready=stored.proposal_ready,
        target_branch_name=stored.target_branch_name,
        base_commit=GitObjectId(stored.base_commit),
        state=stored.state,
        revision=stored.revision,
        opened_by=UserId(stored.opened_by),
        opened_at=stored.opened_at,
        merge=(
            None
            if stored.merge is None
            else ChangeSetMergeFacts(
                change_set_head=GitObjectId(stored.merge.change_set_head),
                merge_commit=GitObjectId(stored.merge.merge_commit),
            )
        ),
        history=tuple(
            ChangeSetHistoryEntry(
                event=entry.event, actor=UserId(entry.actor), at=entry.at, reason=entry.reason
            )
            for entry in stored.history
        ),
        origin=(
            None
            if stored.origin_thread_entries is None
            else ChangeSetOrigin(
                thread_entries=tuple(
                    ThreadEntryRef.parse(text) for text in stored.origin_thread_entries
                )
            )
        ),
        corpus_import=_corpus_import_provenance(stored.corpus_import),
        imported_review_history=stored.imported_review_history,
        effect_fence=FencingToken(stored.effect_fence) if stored.effect_fence is not None else None,
        pending_decisions=tuple(decision_of(d) for d in stored.pending_decisions),
        undelivered_outcomes=stored.undelivered_outcomes,
        undelivered_answers=stored.undelivered_answers,
        erasing=(
            None
            if stored.erasing is None
            else ChangeSetErasure(by=UserId(stored.erasing.by), at=stored.erasing.at)
        ),
    )
