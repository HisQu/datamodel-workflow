"""Collection records in `content_collections`: one per versioned repository (D-1)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.content.domain.collections import CollectionKind, CollectionRecord
from dmw.content.persistence.record_support import require_inserted
from dmw.kernel.ids import CollectionId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

COLLECTIONS_COLLECTION_NAME: Final = "content_collections"


class _CollectionDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    kind: CollectionKind
    name: str
    created_by: uuid.UUID
    created_at: datetime
    archived_at: datetime | None = None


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

    async def list_of_kind(self, kind: CollectionKind) -> list[CollectionRecord]:
        documents = await self._collection.find_many(
            {"kind": kind.value}, sort=[("created_at", SortDirection.ASCENDING)], limit=None
        )
        return [_collection_record(document) for document in documents]

    async def list_for_project(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]:
        documents = await self._collection.find_many(
            {"project_id": project_id.value, "kind": kind.value},
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_collection_record(document) for document in documents]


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
