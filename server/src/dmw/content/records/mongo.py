"""Content records over the kernel's document-collection port (MongoDB in the MVP).

Collections: `content_collections`, `content_item_locations`, `content_change_sets`,
`content_check_runs` (`check_runs_mongo.py`), `content_conflict_checks`,
`content_review_decisions`, `content_comments` and `content_issues` (their own modules).
Indexes are created once by `ensure_ready`, which the content service calls before it reads
or writes, so a database that was down at startup is prepared on first use.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.corpus.import_input import ImportMode
from dmw.content.model.change_sets import (
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetOrigin,
    ChangeSetRecord,
    ChangeSetState,
)
from dmw.content.model.collections import CollectionKind, CollectionRecord
from dmw.content.model.corpus_imports import (
    CorpusImportProvenance,
    ImportedSourceFile,
    SourceVersionChange,
)
from dmw.content.records.candidates_mongo import (
    TERM_CANDIDATES_COLLECTION_NAME,
    MongoTermCandidateRecords,
)
from dmw.content.records.check_runs_mongo import CHECK_RUNS_COLLECTION_NAME, MongoCheckRunRecords
from dmw.content.records.conflict_checks_mongo import (
    CONFLICT_CHECKS_COLLECTION_NAME,
    MongoConflictCheckRecords,
)
from dmw.content.records.discussions_mongo import (
    COMMENTS_COLLECTION_NAME,
    ISSUES_COLLECTION_NAME,
    MongoCommentRecords,
    MongoIssueRecords,
)
from dmw.content.records.impact_decisions_mongo import (
    IMPACT_DECISIONS_COLLECTION_NAME,
    MongoImpactDecisionRecords,
)
from dmw.content.records.item_locations_mongo import MongoItemLocations
from dmw.content.records.record_support import require_inserted
from dmw.content.records.review_decisions_mongo import (
    REVIEW_DECISIONS_COLLECTION_NAME,
    MongoReviewDecisionRecords,
)
from dmw.content.records.review_marks_mongo import (
    REVIEW_MARKS_COLLECTION_NAME,
    MongoReviewMarkRecords,
)
from dmw.content.records.review_requests_mongo import (
    REVIEW_REQUESTS_COLLECTION_NAME,
    MongoReviewRequestRecords,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId, ThreadEntryRef

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

COLLECTIONS_COLLECTION_NAME: Final = "content_collections"
ITEM_LOCATIONS_COLLECTION_NAME: Final = "content_item_locations"
CHANGE_SETS_COLLECTION_NAME: Final = "content_change_sets"


class _CollectionDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    kind: CollectionKind
    name: str
    created_by: uuid.UUID
    created_at: datetime
    archived_at: datetime | None = None


class _HistoryEntryDocument(StoredDocument):
    event: ChangeSetEvent
    actor: uuid.UUID
    at: datetime
    reason: str


class _MergeDocument(StoredDocument):
    change_set_head: str
    merge_commit: str


class _ImportedSourceFileDocument(StoredDocument):
    input: str
    path: str
    sha256: str
    size_bytes: int


class _SourceVersionChangeDocument(StoredDocument):
    source_id: str
    old: str | None
    new: str


class _CorpusImportDocument(StoredDocument):
    tool: str
    runtime: str
    environment_digest: str | None
    source_files: tuple[_ImportedSourceFileDocument, ...]
    import_sha256: str
    mode: ImportMode
    source_version: _SourceVersionChangeDocument | None = None
    """Imports before M3-1 have none."""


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
    proposal_ready: bool = True
    origin_thread_entries: tuple[str, ...] | None = None
    """Records written before M5 have no origin."""
    corpus_import: _CorpusImportDocument | None = None
    """Only on corpus change sets a tool step proposed."""


@final
class MongoCollectionRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="project_kind_created_at",
            keys=(
                ("project_id", SortDirection.ASCENDING),
                ("kind", SortDirection.ASCENDING),
                ("created_at", SortDirection.ASCENDING),
            ),
        ),
        IndexDefinition(
            name="one_project_content_per_project",
            keys=(("project_id", SortDirection.ASCENDING),),
            unique=True,
            partial_filter={"kind": CollectionKind.PROJECT_CONTENT.value},
        ),
        IndexDefinition(
            name="one_workspace_per_project",
            keys=(("project_id", SortDirection.ASCENDING),),
            unique=True,
            partial_filter={"kind": CollectionKind.WORKSPACE.value},
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def insert(self, record: CollectionRecord) -> None:
        stored = _CollectionDocument(
            id=record.collection_id.value,
            project_id=record.project_id.value,
            kind=record.kind,
            name=record.name,
            created_by=record.created_by.value,
            created_at=record.created_at,
            archived_at=record.archived_at,
        )
        require_inserted(await self._collection.insert_one(stored.to_document()), "collection")

    async def find(self, collection_id: CollectionId) -> CollectionRecord | None:
        document = await self._collection.find_one({"_id": collection_id.value})
        return None if document is None else _collection_record(document)

    async def archive(self, collection_id: CollectionId, at: datetime) -> bool:
        return await self._collection.update_one(
            {"_id": collection_id.value, "archived_at": None}, {"$set": {"archived_at": at}}
        )

    async def list_for_project(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]:
        documents = await self._collection.find_many(
            {"project_id": project_id.value, "kind": kind.value},
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_collection_record(document) for document in documents]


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
            name="collection_opened_at",
            keys=(
                ("collection_id", SortDirection.ASCENDING),
                ("opened_at", SortDirection.DESCENDING),
            ),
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

    async def find_by_client_key(
        self, collection_id: CollectionId, actor: UserId, client_key: str
    ) -> ChangeSetRecord | None:
        document = await self._collection.find_one(
            {
                "collection_id": collection_id.value,
                "opened_by": actor.value,
                "client_key": client_key,
            }
        )
        return None if document is None else _change_set_record(document)

    async def list_for_collection(
        self, collection_id: CollectionId, state: ChangeSetState | None, limit: int
    ) -> list[ChangeSetRecord]:
        query: Document = {"collection_id": collection_id.value}
        if state is not None:
            query["state"] = state.value
        documents = await self._collection.find_many(
            query, sort=[("opened_at", SortDirection.DESCENDING)], limit=limit
        )
        return [_change_set_record(document) for document in documents]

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


@final
class MongoContentRecords:
    """The record stores over one database connection, and their index setup."""

    __slots__ = (
        "_collections",
        "_ready",
        "_ready_lock",
        "change_sets",
        "check_runs",
        "collections",
        "comments",
        "conflict_checks",
        "impact_decisions",
        "issues",
        "item_locations",
        "review_decisions",
        "review_marks",
        "review_requests",
        "term_candidates",
    )

    def __init__(self, connection: DatabaseConnection) -> None:
        collections_collection = connection.document_collection(COLLECTIONS_COLLECTION_NAME)
        change_sets_collection = connection.document_collection(CHANGE_SETS_COLLECTION_NAME)
        check_runs_collection = connection.document_collection(CHECK_RUNS_COLLECTION_NAME)
        conflict_checks_collection = connection.document_collection(CONFLICT_CHECKS_COLLECTION_NAME)
        impact_decisions_collection = connection.document_collection(
            IMPACT_DECISIONS_COLLECTION_NAME
        )
        decisions_collection = connection.document_collection(REVIEW_DECISIONS_COLLECTION_NAME)
        comments_collection = connection.document_collection(COMMENTS_COLLECTION_NAME)
        issues_collection = connection.document_collection(ISSUES_COLLECTION_NAME)
        candidates_collection = connection.document_collection(TERM_CANDIDATES_COLLECTION_NAME)
        marks_collection = connection.document_collection(REVIEW_MARKS_COLLECTION_NAME)
        requests_collection = connection.document_collection(REVIEW_REQUESTS_COLLECTION_NAME)
        self._collections: Final = (
            (collections_collection, MongoCollectionRecords.INDEXES),
            (change_sets_collection, MongoChangeSetRecords.INDEXES),
            (check_runs_collection, MongoCheckRunRecords.INDEXES),
            (conflict_checks_collection, MongoConflictCheckRecords.INDEXES),
            (decisions_collection, MongoReviewDecisionRecords.INDEXES),
            (impact_decisions_collection, MongoImpactDecisionRecords.INDEXES),
            (comments_collection, MongoCommentRecords.INDEXES),
            (issues_collection, MongoIssueRecords.INDEXES),
            (candidates_collection, MongoTermCandidateRecords.INDEXES),
            (marks_collection, MongoReviewMarkRecords.INDEXES),
            (requests_collection, MongoReviewRequestRecords.INDEXES),
        )
        self.collections: Final = MongoCollectionRecords(collections_collection)
        self.item_locations: Final = MongoItemLocations(
            connection.document_collection(ITEM_LOCATIONS_COLLECTION_NAME)
        )
        self.change_sets: Final = MongoChangeSetRecords(change_sets_collection)
        self.check_runs: Final = MongoCheckRunRecords(check_runs_collection)
        self.conflict_checks: Final = MongoConflictCheckRecords(conflict_checks_collection)
        self.impact_decisions: Final = MongoImpactDecisionRecords(impact_decisions_collection)
        self.review_decisions: Final = MongoReviewDecisionRecords(decisions_collection)
        self.comments: Final = MongoCommentRecords(comments_collection)
        self.issues: Final = MongoIssueRecords(issues_collection)
        self.term_candidates: Final = MongoTermCandidateRecords(candidates_collection)
        self.review_marks: Final = MongoReviewMarkRecords(marks_collection)
        self.review_requests: Final = MongoReviewRequestRecords(requests_collection)
        self._ready: Final = asyncio.Event()
        self._ready_lock: Final = asyncio.Lock()

    async def ensure_ready(self) -> None:
        if self._ready.is_set():
            return
        async with self._ready_lock:
            if self._ready.is_set():
                return
            for collection, indexes in self._collections:
                await collection.ensure_indexes(indexes)
            self._ready.set()


def _collection_record(document: Document) -> CollectionRecord:
    stored = _CollectionDocument.from_document(document)
    return CollectionRecord(
        collection_id=CollectionId(stored.id),
        project_id=ProjectId(stored.project_id),
        kind=stored.kind,
        name=stored.name,
        created_by=UserId(stored.created_by),
        created_at=stored.created_at,
        archived_at=stored.archived_at,
    )


def _change_set_document(record: ChangeSetRecord) -> _ChangeSetDocument:
    return _ChangeSetDocument(
        id=record.change_set_id.value,
        collection_id=record.collection_id.value,
        title=record.title,
        description=record.description,
        client_key=record.client_key,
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
            _ImportedSourceFileDocument(
                input=source.input,
                path=source.path,
                sha256=source.sha256,
                size_bytes=source.size_bytes,
            )
            for source in provenance.source_files
        ),
        import_sha256=provenance.import_sha256,
        mode=provenance.mode,
        source_version=None
        if provenance.source_version is None
        else _SourceVersionChangeDocument(
            source_id=provenance.source_version.source_id,
            old=provenance.source_version.old,
            new=provenance.source_version.new,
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
        source_files=tuple(
            ImportedSourceFile(
                input=source.input,
                path=source.path,
                sha256=source.sha256,
                size_bytes=source.size_bytes,
            )
            for source in stored.source_files
        ),
        import_sha256=stored.import_sha256,
        mode=stored.mode,
        source_version=None
        if stored.source_version is None
        else SourceVersionChange(
            source_id=stored.source_version.source_id,
            old=stored.source_version.old,
            new=stored.source_version.new,
        ),
    )


def _change_set_record(document: Document) -> ChangeSetRecord:
    stored = _ChangeSetDocument.from_document(document)
    return ChangeSetRecord(
        change_set_id=ChangeSetId(stored.id),
        collection_id=CollectionId(stored.collection_id),
        title=stored.title,
        description=stored.description,
        client_key=stored.client_key,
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
    )
