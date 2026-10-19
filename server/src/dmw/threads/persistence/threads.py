"""`threads_threads`: what never changes about a Thread, and a projection of its log.

The insert of an entry is the commit point (T-1). Fields derived from the log are a
projection written afterwards and tagged with the entry number they reflect
(`projected_through`); a write only moves it forward, so a crash leaves it behind, never
ahead, and a reader who needs it current folds the missing entries.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.documents import (
    IndexDefinition,
    InsertOutcome,
    SortDirection,
    TextIndexDefinition,
)
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.domain.lifecycles import ThreadState

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.domain.path_types import PathView

THREADS_COLLECTION_NAME: Final = "threads_threads"


class StoredThread(StoredDocument):
    thread_id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    title: str
    parent: str | None
    """The fork point `<thread id>#<number>`, or `None` for a started Thread."""
    parent_thread_id: uuid.UUID | None
    first_own_number: int
    created_at: datetime
    created_by: uuid.UUID
    creation_key: str | None
    """The client's idempotency key of the start or fork."""
    projected_through: int
    state: ThreadState
    host: uuid.UUID
    attached_connector: uuid.UUID | None
    workflow: str | None
    open_turn_id: uuid.UUID | None
    last_entry_at: datetime


@dataclass(frozen=True, slots=True)
class ThreadRecord:
    thread_id: ThreadId
    project_id: ProjectId
    title: str
    parent: ThreadEntryRef | None
    first_own_number: int
    created_at: datetime
    created_by: UserId
    projected_through: int
    state: ThreadState
    host: UserId
    attached_connector: ConnectorId | None
    workflow: str | None
    open_turn_id: uuid.UUID | None
    last_entry_at: datetime

    @classmethod
    def of(cls, stored: StoredThread) -> ThreadRecord:
        return cls(
            thread_id=ThreadId(stored.thread_id),
            project_id=ProjectId(stored.project_id),
            title=stored.title,
            parent=ThreadEntryRef.parse(stored.parent) if stored.parent is not None else None,
            first_own_number=stored.first_own_number,
            created_at=stored.created_at,
            created_by=UserId(stored.created_by),
            projected_through=stored.projected_through,
            state=stored.state,
            host=UserId(stored.host),
            attached_connector=(
                ConnectorId(stored.attached_connector)
                if stored.attached_connector is not None
                else None
            ),
            workflow=stored.workflow,
            open_turn_id=stored.open_turn_id,
            last_entry_at=stored.last_entry_at,
        )


@final
class ThreadRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            THREADS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="creator_key_unique",
                    keys=(
                        ("created_by", SortDirection.ASCENDING),
                        ("creation_key", SortDirection.ASCENDING),
                    ),
                    unique=True,
                    partial_filter={"creation_key": {"$type": "string"}},
                ),
                IndexDefinition(
                    name="parent_thread",
                    keys=(("parent_thread_id", SortDirection.ASCENDING),),
                ),
                IndexDefinition(
                    name="project_recent",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("last_entry_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(
                    name="connector_state",
                    keys=(
                        ("attached_connector", SortDirection.ASCENDING),
                        ("state", SortDirection.ASCENDING),
                    ),
                ),
                TextIndexDefinition(name="title_text", fields=("title",)),
            ]
        )

    async def insert(self, stored: StoredThread) -> InsertOutcome:
        return await self._collection.insert_one(stored.to_document())

    async def find(self, thread_id: ThreadId) -> ThreadRecord | None:
        found = await self._collection.find_one({"_id": thread_id.value})
        return ThreadRecord.of(StoredThread.from_document(found)) if found is not None else None

    async def find_by_creation_key(self, created_by: UserId, key: str) -> ThreadRecord | None:
        found = await self._collection.find_one(
            {"created_by": created_by.value, "creation_key": key}
        )
        return ThreadRecord.of(StoredThread.from_document(found)) if found is not None else None

    async def project(self, view: PathView, *, last_entry_at: datetime) -> None:
        """Write the projection of `view`, unless a newer one is stored already."""
        await self._collection.update_one(
            {
                "_id": uuid.UUID(view.thread_id),
                "projected_through": {"$lt": view.last_number},
            },
            {
                "$set": {
                    "projected_through": view.last_number,
                    "state": view.state.value,
                    "host": uuid.UUID(view.host),
                    "attached_connector": (
                        uuid.UUID(view.attached_connector)
                        if view.attached_connector is not None
                        else None
                    ),
                    "workflow": view.workflow,
                    "open_turn_id": (
                        uuid.UUID(view.open_turn.turn_id) if view.open_turn is not None else None
                    ),
                    "last_entry_at": last_entry_at,
                }
            },
        )

    async def list_of_project(self, project_id: ProjectId, *, limit: int) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"project_id": project_id.value},
            sort=[("last_entry_at", SortDirection.DESCENDING)],
            limit=limit,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_forks_of(self, thread_id: ThreadId) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"parent_thread_id": thread_id.value},
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_in_state(self, state: ThreadState) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"state": state.value}, sort=[("_id", SortDirection.ASCENDING)], limit=None
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_not_closed(self) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {"state": {"$ne": ThreadState.CLOSED.value}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def list_attached_to(
        self, connector_id: ConnectorId, states: Sequence[ThreadState]
    ) -> list[ThreadRecord]:
        found = await self._collection.find_many(
            {
                "attached_connector": connector_id.value,
                "state": {"$in": [state.value for state in states]},
            },
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]

    async def search_titles(
        self, project_ids: Sequence[ProjectId], query: str, *, limit: int
    ) -> list[ThreadRecord]:
        found = await self._collection.find_text(
            query,
            {"project_id": {"$in": [project_id.value for project_id in project_ids]}},
            limit=limit,
        )
        return [ThreadRecord.of(StoredThread.from_document(document)) for document in found]
