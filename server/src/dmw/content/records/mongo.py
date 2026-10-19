"""Content records over the kernel's document-collection port (MongoDB in the MVP).

Collections: `content_collections`, `content_item_locations`, `content_change_sets` and
`content_check_runs` (`check_runs_mongo.py`). Indexes are created once by `ensure_ready`,
which the content service calls before it reads or writes, so a database that was down at
startup is prepared on first use.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.model.change_sets import (
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetRecord,
    ChangeSetState,
)
from dmw.content.model.collections import CollectionKind, CollectionRecord
from dmw.content.records.check_runs_mongo import CHECK_RUNS_COLLECTION_NAME, MongoCheckRunRecords
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

COLLECTIONS_COLLECTION_NAME: Final = "content_collections"
ITEM_LOCATIONS_COLLECTION_NAME: Final = "content_item_locations"
CHANGE_SETS_COLLECTION_NAME: Final = "content_change_sets"
ITEM_LOCATION_WRITES_IN_FLIGHT: Final = 64
"""How many item locations an import registers at once."""


class _CollectionDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    kind: CollectionKind
    name: str
    created_by: uuid.UUID
    created_at: datetime


class _ItemLocationDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    collection_id: uuid.UUID


class _HistoryEntryDocument(StoredDocument):
    event: ChangeSetEvent
    actor: uuid.UUID
    at: datetime
    reason: str


class _MergeDocument(StoredDocument):
    change_set_head: str
    merge_commit: str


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
        )
        _require_inserted(await self._collection.insert_one(stored.to_document()), "collection")

    async def find(self, collection_id: CollectionId) -> CollectionRecord | None:
        document = await self._collection.find_one({"_id": collection_id.value})
        return None if document is None else _collection_record(document)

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
class MongoItemLocations:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def register(self, collection_id: CollectionId, item_ids: Sequence[ItemId]) -> None:
        writes_in_flight = asyncio.Semaphore(ITEM_LOCATION_WRITES_IN_FLIGHT)

        async def register_one(item_id: ItemId) -> None:
            stored = _ItemLocationDocument(id=item_id.value, collection_id=collection_id.value)
            async with writes_in_flight:
                # A duplicate is the same item registered before: registering is idempotent.
                await self._collection.insert_one(stored.to_document())

        async with asyncio.TaskGroup() as task_group:
            for item_id in item_ids:
                task_group.create_task(register_one(item_id))

    async def collection_of(self, item_id: ItemId) -> CollectionId | None:
        document = await self._collection.find_one({"_id": item_id.value})
        if document is None:
            return None
        return CollectionId(_ItemLocationDocument.from_document(document).collection_id)


@final
class MongoChangeSetRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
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
        _require_inserted(await self._collection.insert_one(document), "change_set")

    async def find(self, change_set_id: ChangeSetId) -> ChangeSetRecord | None:
        document = await self._collection.find_one({"_id": change_set_id.value})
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
        "item_locations",
    )

    def __init__(self, connection: DatabaseConnection) -> None:
        collections_collection = connection.document_collection(COLLECTIONS_COLLECTION_NAME)
        change_sets_collection = connection.document_collection(CHANGE_SETS_COLLECTION_NAME)
        check_runs_collection = connection.document_collection(CHECK_RUNS_COLLECTION_NAME)
        self._collections: Final = (
            (collections_collection, MongoCollectionRecords.INDEXES),
            (change_sets_collection, MongoChangeSetRecords.INDEXES),
            (check_runs_collection, MongoCheckRunRecords.INDEXES),
        )
        self.collections: Final = MongoCollectionRecords(collections_collection)
        self.item_locations: Final = MongoItemLocations(
            connection.document_collection(ITEM_LOCATIONS_COLLECTION_NAME)
        )
        self.change_sets: Final = MongoChangeSetRecords(change_sets_collection)
        self.check_runs: Final = MongoCheckRunRecords(check_runs_collection)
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


def _require_inserted(outcome: InsertOutcome, resource_kind: str) -> None:
    if outcome is InsertOutcome.DUPLICATE_KEY:
        raise DmwError(
            ErrorCode.RESOURCE_ALREADY_EXISTS,
            "A record with this ID already exists.",
            details={"resource_kind": resource_kind},
        )


def _collection_record(document: Document) -> CollectionRecord:
    stored = _CollectionDocument.from_document(document)
    return CollectionRecord(
        collection_id=CollectionId(stored.id),
        project_id=ProjectId(stored.project_id),
        kind=stored.kind,
        name=stored.name,
        created_by=UserId(stored.created_by),
        created_at=stored.created_at,
    )


def _change_set_document(record: ChangeSetRecord) -> _ChangeSetDocument:
    return _ChangeSetDocument(
        id=record.change_set_id.value,
        collection_id=record.collection_id.value,
        title=record.title,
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
    )


def _change_set_record(document: Document) -> ChangeSetRecord:
    stored = _ChangeSetDocument.from_document(document)
    return ChangeSetRecord(
        change_set_id=ChangeSetId(stored.id),
        collection_id=CollectionId(stored.collection_id),
        title=stored.title,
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
    )
