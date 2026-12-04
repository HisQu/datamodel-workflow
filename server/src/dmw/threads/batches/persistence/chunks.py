"""`threads_batch_chunks`: the change sets a batch proposes for groups of finished items.

A chunk is a durable effect with its own identity, `<batch id>#<chunk number>` (audit
RC-1). It is written as `proposing` before the change set is opened and `proposed` with
the change set's ID after, so a restart in between finds it and looks for the change
set by its origin before it proposes again.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Final, final

from pydantic import BeforeValidator, Field

from dmw.kernel.ids import BatchId, ChangeSetId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.domain.turn_entries import RecordedProblem
from dmw.threads.persistence.former_problems import upcast_problem

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

CHUNKS_COLLECTION_NAME: Final = "threads_batch_chunks"


class ChunkState(StrEnum):
    PROPOSING = "proposing"
    PROPOSED = "proposed"
    FAILED = "failed"
    EMPTY = "empty"
    """Its items proposed no content annotations."""


class StoredChunk(StoredDocument):
    record_id: str = Field(alias="_id")
    batch_id: uuid.UUID
    number: int
    item_indexes: list[int]
    state: ChunkState
    change_set_id: uuid.UUID | None
    problem: Annotated[RecordedProblem | None, BeforeValidator(upcast_problem)]
    """Whole; an older reduced one reads as whole (M1-4)."""
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ChunkRecord:
    batch_id: BatchId
    number: int
    item_indexes: tuple[int, ...]
    state: ChunkState
    change_set_id: ChangeSetId | None
    problem: RecordedProblem | None
    updated_at: datetime

    @classmethod
    def of(cls, stored: StoredChunk) -> ChunkRecord:
        return cls(
            batch_id=BatchId(stored.batch_id),
            number=stored.number,
            item_indexes=tuple(stored.item_indexes),
            state=stored.state,
            change_set_id=(
                ChangeSetId(stored.change_set_id) if stored.change_set_id is not None else None
            ),
            problem=stored.problem,
            updated_at=stored.updated_at,
        )


def chunk_record_id(batch_id: BatchId, number: int) -> str:
    return f"{batch_id}#{number}"


@final
class BatchChunkRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            CHUNKS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="batch_number",
                    keys=(
                        ("batch_id", SortDirection.ASCENDING),
                        ("number", SortDirection.ASCENDING),
                    ),
                    unique=True,
                )
            ]
        )

    async def insert(self, stored: StoredChunk) -> bool:
        return await self._collection.insert_one(stored.to_document()) is InsertOutcome.INSERTED

    async def find(self, batch_id: BatchId, number: int) -> ChunkRecord | None:
        found = await self._collection.find_one({"_id": chunk_record_id(batch_id, number)})
        return ChunkRecord.of(StoredChunk.from_document(found)) if found is not None else None

    async def of_batch(self, batch_id: BatchId) -> list[ChunkRecord]:
        found = await self._collection.find_many(
            {"batch_id": batch_id.value}, sort=[("number", SortDirection.ASCENDING)], limit=None
        )
        return [ChunkRecord.of(StoredChunk.from_document(document)) for document in found]

    async def reopen(self, chunk: ChunkRecord, now: datetime) -> ChunkRecord | None:
        """A failed chunk is proposed again; `None` if another task reopened it first."""
        updated = await self._collection.find_one_and_update(
            {
                "_id": chunk_record_id(chunk.batch_id, chunk.number),
                "state": ChunkState.FAILED.value,
            },
            {"$set": {"state": ChunkState.PROPOSING.value, "problem": None, "updated_at": now}},
        )
        return ChunkRecord.of(StoredChunk.from_document(updated)) if updated is not None else None

    async def finish(
        self,
        chunk: ChunkRecord,
        state: ChunkState,
        *,
        change_set_id: ChangeSetId | None,
        problem: RecordedProblem | None,
        now: datetime,
    ) -> None:
        """Record how a `proposing` chunk ended; a chunk that already ended stays."""
        await self._collection.update_one(
            {
                "_id": chunk_record_id(chunk.batch_id, chunk.number),
                "state": ChunkState.PROPOSING.value,
            },
            {
                "$set": {
                    "state": state.value,
                    "change_set_id": change_set_id.value if change_set_id is not None else None,
                    "problem": problem.model_dump(mode="python") if problem is not None else None,
                    "updated_at": now,
                }
            },
        )
