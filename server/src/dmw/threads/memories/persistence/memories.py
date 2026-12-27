"""`threads_memories`: one document per memory (memory.md MEM-1).

Only the title and the note are stored as text, and only they are text-indexed: a source
is an entry reference and a span, read from the entry each time (invariant 1). A state
change is a conditional update on the state the writer read.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, Literal, final

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.ids import MemoryId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.persistence.documents import (
    IndexDefinition,
    InsertOutcome,
    SortDirection,
    TextIndexDefinition,
)
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.memories.domain.memory import (
    Memory,
    MemoryAttachment,
    MemoryOrigin,
    MemorySource,
    OriginKind,
)
from dmw.threads.memories.domain.states import OFFERED_STATES, MemoryEvent, MemoryState

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

MEMORIES_COLLECTION_NAME: Final = "threads_memories"
MAXIMUM_LISTED: Final = 1000
"""Above every per-project maximum of active memories, so a listing is never cut short."""


class _Part(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StoredSource(_Part):
    entry: str
    start: int
    end: int


class StoredOrigin(_Part):
    kind: OriginKind
    user_id: uuid.UUID
    turn_id: uuid.UUID | None


class StoredAttachment(_Part):
    thread_id: uuid.UUID
    step_key: str | None


class StoredMemory(StoredDocument):
    memory_id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    scope: Literal["project", "personal"] | None = Field(default=None, exclude=True)
    """Retired (J-01 (a)): every memory is its owner's. Memories stored before hold it; it is
    read and ignored, never written, and `upgrades/personal_only.py` removes it."""
    owner_user_id: uuid.UUID
    title: str
    note: str | None
    reason: str | None
    sources: list[StoredSource]
    origin: StoredOrigin
    state: MemoryState
    confirmed_by: uuid.UUID | None
    replaces: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    """When it last changed state or wording: what the purge measures."""
    last_used_at: datetime | None
    use_count: int
    stale_since: datetime | None
    retired_at: datetime | None
    kept_in: uuid.UUID | None = None
    """Absent from memories kept before keep Threads existed."""
    attached_to: StoredAttachment | None = None

    @classmethod
    def of(cls, memory: Memory) -> StoredMemory:
        return cls(
            memory_id=memory.memory_id.value,
            project_id=memory.project_id.value,
            owner_user_id=memory.owner_user_id.value,
            title=memory.title,
            note=memory.note,
            reason=memory.reason,
            sources=[
                StoredSource(entry=str(source.entry), start=source.start, end=source.end)
                for source in memory.sources
            ],
            origin=StoredOrigin(
                kind=memory.origin.kind,
                user_id=memory.origin.user_id.value,
                turn_id=memory.origin.turn_id.value if memory.origin.turn_id else None,
            ),
            state=memory.state,
            confirmed_by=memory.confirmed_by.value if memory.confirmed_by else None,
            replaces=memory.replaces.value if memory.replaces else None,
            created_at=memory.created_at,
            updated_at=memory.updated_at,
            last_used_at=memory.last_used_at,
            use_count=memory.use_count,
            stale_since=memory.stale_since,
            retired_at=memory.retired_at,
            kept_in=memory.kept_in.value if memory.kept_in else None,
            attached_to=(
                StoredAttachment(
                    thread_id=memory.attached_to.thread_id.value,
                    step_key=memory.attached_to.step_key,
                )
                if memory.attached_to is not None
                else None
            ),
        )

    def memory(self) -> Memory:
        origin = self.origin
        return Memory(
            memory_id=MemoryId(self.memory_id),
            project_id=ProjectId(self.project_id),
            owner_user_id=UserId(self.owner_user_id),
            title=self.title,
            note=self.note,
            reason=self.reason,
            sources=tuple(
                MemorySource(
                    entry=ThreadEntryRef.parse(source.entry), start=source.start, end=source.end
                )
                for source in self.sources
            ),
            origin=MemoryOrigin(
                kind=origin.kind,
                user_id=UserId(origin.user_id),
                turn_id=TurnId(origin.turn_id) if origin.turn_id else None,
            ),
            state=self.state,
            confirmed_by=UserId(self.confirmed_by) if self.confirmed_by else None,
            replaces=MemoryId(self.replaces) if self.replaces else None,
            created_at=self.created_at,
            updated_at=self.updated_at,
            last_used_at=self.last_used_at,
            use_count=self.use_count,
            stale_since=self.stale_since,
            retired_at=self.retired_at,
            kept_in=ThreadId(self.kept_in) if self.kept_in else None,
            attached_to=(
                MemoryAttachment(
                    thread_id=ThreadId(self.attached_to.thread_id),
                    step_key=self.attached_to.step_key,
                )
                if self.attached_to is not None
                else None
            ),
        )


def _memory(document: Document) -> Memory:
    return StoredMemory.from_document(document).memory()


def visible_to(project_id: ProjectId, reader: UserId) -> Document:
    """The project's memories `reader` may see: their own (invariant 3)."""
    return {"project_id": project_id.value, "owner_user_id": reader.value}


@final
class MemoryRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            MEMORIES_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="project_state",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("state", SortDirection.ASCENDING),
                        ("updated_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(
                    name="saving_turn",
                    keys=(("origin.turn_id", SortDirection.ASCENDING),),
                    partial_filter={"origin.kind": OriginKind.AGENT.value},
                ),
                IndexDefinition(
                    name="one_memory_per_keep_thread",
                    keys=(("kept_in", SortDirection.ASCENDING),),
                    unique=True,
                    partial_filter={"kept_in": {"$type": "binData"}},
                ),
                IndexDefinition(
                    name="attached_to_thread",
                    keys=(("attached_to.thread_id", SortDirection.ASCENDING),),
                ),
                IndexDefinition(
                    name="owner_state",
                    keys=(
                        ("owner_user_id", SortDirection.ASCENDING),
                        ("state", SortDirection.ASCENDING),
                        ("updated_at", SortDirection.DESCENDING),
                    ),
                ),
                TextIndexDefinition(name="memory_text", fields=("title", "note")),
            ]
        )

    async def insert(self, memory: Memory) -> InsertOutcome:
        """`DUPLICATE_KEY` when another memory is already kept in its keep Thread."""
        return await self._collection.insert_one(StoredMemory.of(memory).to_document())

    async def find(self, memory_id: MemoryId) -> Memory | None:
        found = await self._collection.find_one({"_id": memory_id.value})
        return _memory(found) if found is not None else None

    async def find_many(self, memory_ids: Sequence[MemoryId]) -> list[Memory]:
        found = await self._collection.find_many(
            {"_id": {"$in": [memory_id.value for memory_id in memory_ids]}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_memory(document) for document in found]

    async def list_visible(
        self,
        project_id: ProjectId,
        reader: UserId,
        *,
        states: Sequence[MemoryState],
        attached_to: ThreadId | None = None,
        kept_in: ThreadId | None = None,
    ) -> list[Memory]:
        """Newest change first; `attached_to`, only those kept from that Thread; `kept_in`,
        the one kept in that Thread."""
        query = visible_to(project_id, reader)
        query["state"] = {"$in": [state.value for state in states]}
        if attached_to is not None:
            query["attached_to.thread_id"] = attached_to.value
        if kept_in is not None:
            query["kept_in"] = kept_in.value
        found = await self._collection.find_many(
            query, sort=[("updated_at", SortDirection.DESCENDING)], limit=MAXIMUM_LISTED
        )
        return [_memory(document) for document in found]

    async def list_owned(self, owner: UserId, *, states: Sequence[MemoryState]) -> list[Memory]:
        """`owner`'s memories in every project, those they can no longer open included, newest
        change first; never cut short, since a person finds here what they want to delete."""
        found = await self._collection.find_many(
            {"owner_user_id": owner.value, "state": {"$in": [state.value for state in states]}},
            sort=[("updated_at", SortDirection.DESCENDING)],
            limit=None,
        )
        return [_memory(document) for document in found]

    async def search(
        self, project_id: ProjectId, reader: UserId, text: str, *, limit: int
    ) -> list[Memory]:
        """Offered memories whose title or note holds the words of `text`, best first."""
        query = visible_to(project_id, reader)
        query["state"] = {"$in": [state.value for state in OFFERED_STATES]}
        found = await self._collection.find_text(text, query, limit=limit)
        return [_memory(document) for document in found]

    async def count_active(self, project_id: ProjectId, owner: UserId) -> int:
        """The owner's offered and proposed memories in the project."""
        query = visible_to(project_id, owner)
        query["state"] = {"$in": [state.value for state in (*OFFERED_STATES, MemoryState.PROPOSED)]}
        return await self._collection.count(query)

    async def count_saved_in_turn(self, turn_id: TurnId) -> int:
        return await self._collection.count(
            {"origin.kind": OriginKind.AGENT.value, "origin.turn_id": turn_id.value}
        )

    async def in_state_since(
        self, project_id: ProjectId, state: MemoryState, before: datetime, *, field: str
    ) -> list[Memory]:
        """Memories in `state` whose date `field` is before `before` (cleanup)."""
        found = await self._collection.find_many(
            {"project_id": project_id.value, "state": state.value, field: {"$lt": before}},
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_memory(document) for document in found]

    async def unused_since(self, project_id: ProjectId, before: datetime) -> list[Memory]:
        """Active memories last used, or created if never used, before `before`."""
        found = await self._collection.find_many(
            {
                "project_id": project_id.value,
                "state": MemoryState.ACTIVE.value,
                "$or": [
                    {"last_used_at": {"$lt": before}},
                    {"last_used_at": None, "created_at": {"$lt": before}},
                ],
            },
            sort=[("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_memory(document) for document in found]

    async def move(
        self,
        memory: Memory,
        event: MemoryEvent,
        target: MemoryState,
        *,
        actor: UserId | None,
        now: datetime,
    ) -> Memory | None:
        """Move from the state the caller read to `target`; `None` if it moved meanwhile."""
        changes: Document = {"state": target.value, "updated_at": now}
        if event is MemoryEvent.CONFIRM and actor is not None:
            changes["confirmed_by"] = actor.value
        if event is MemoryEvent.KEEP:
            changes["last_used_at"] = now
        if target is MemoryState.STALE:
            changes["stale_since"] = now
        elif target is MemoryState.RETIRED:
            changes["retired_at"] = now
        elif target is MemoryState.ACTIVE:
            changes.update({"stale_since": None, "retired_at": None})
        updated = await self._collection.find_one_and_update(
            {"_id": memory.memory_id.value, "state": memory.state.value}, {"$set": changes}
        )
        return _memory(updated) if updated is not None else None

    async def find_kept_in(self, thread_id: ThreadId) -> Memory | None:
        """The memory a keep Thread keeps, if it has one yet."""
        found = await self._collection.find_one({"kept_in": thread_id.value})
        return _memory(found) if found is not None else None

    async def set_kept_in(self, memory_id: MemoryId, thread_id: ThreadId) -> Memory | None:
        """Name the memory's keep Thread, once."""
        updated = await self._collection.find_one_and_update(
            {"_id": memory_id.value, "kept_in": None}, {"$set": {"kept_in": thread_id.value}}
        )
        return _memory(updated) if updated is not None else await self.find(memory_id)

    async def reword(
        self, memory: Memory, *, title: str, note: str | None, now: datetime
    ) -> Memory | None:
        """New title and note, in the state the caller read; `None` if it moved meanwhile."""
        updated = await self._collection.find_one_and_update(
            {"_id": memory.memory_id.value, "state": memory.state.value},
            {"$set": {"title": title, "note": note, "updated_at": now}},
        )
        return _memory(updated) if updated is not None else None

    async def record_use(self, memory_ids: Sequence[MemoryId], now: datetime) -> None:
        await self._collection.update_many(
            {"_id": {"$in": [memory_id.value for memory_id in memory_ids]}},
            {"$set": {"last_used_at": now}, "$inc": {"use_count": 1}},
        )

    async def delete(self, memory_id: MemoryId) -> bool:
        return await self._collection.delete_one({"_id": memory_id.value})

    async def purge(self, project_id: ProjectId, before: datetime) -> int:
        """Delete retired and discarded memories unchanged since before `before`."""
        return await self._collection.delete_many(
            {
                "project_id": project_id.value,
                "state": {"$in": [MemoryState.RETIRED.value, MemoryState.DISCARDED.value]},
                "updated_at": {"$lt": before},
            }
        )
