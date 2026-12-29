"""`threads_batch_items`: one record per document or segment of a batch.

The record is a projection of its child Thread's log (the item's state, problem, turns
and usage), written by conditional updates on the state and revision the writer read.
Its `_id` is `<batch id>#<index>`, so planning an item twice inserts it once.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Final, final

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from dmw.content.public.process import BatchUnit
from dmw.kernel.ids import BatchId, ThreadId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.batches.domain.identity import BatchAttemptKey, BatchItemKey
from dmw.threads.batches.domain.observation import ItemProblem, StepTurn, UsageSum
from dmw.threads.batches.domain.scheduling import ItemCounts
from dmw.threads.batches.domain.states import BATCH_ITEM_STATE_MACHINE, BatchItemState
from dmw.threads.persistence.former_problems import upcast_step_problem
from dmw.threads.protocol.turns import TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.batches.domain.states import BatchItemEvent

ITEMS_COLLECTION_NAME: Final = "threads_batch_items"


class _Part(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


StoredItemProblem = Annotated[ItemProblem | None, BeforeValidator(upcast_step_problem)]
"""An item's problem as stored, whole; an older reduced one reads as whole (M1-4)."""


class StoredAttempt(_Part):
    """An earlier attempt: its child Thread and how it ended."""

    attempt: int
    thread_id: uuid.UUID | None
    state: BatchItemState
    problem: StoredItemProblem


class StoredStepTurn(_Part):
    step_key: str
    turn_id: str
    outcome: TurnOutcome | None


class StoredUsage(_Part):
    turns: int
    input_tokens: int | None
    output_tokens: int | None
    cost: dict[str, float]

    @classmethod
    def of(cls, usage: UsageSum) -> StoredUsage:
        return cls(
            turns=usage.turns,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost=dict(usage.cost),
        )

    def value(self) -> UsageSum:
        return UsageSum(
            turns=self.turns,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            cost=dict(self.cost),
        )


NO_USAGE: Final = StoredUsage(turns=0, input_tokens=None, output_tokens=None, cost={})


class StoredItem(StoredDocument):
    record_id: str = Field(alias="_id")
    batch_id: uuid.UUID
    index: int
    unit: str
    """The document `VersionRef` or `SegmentRef` the child Thread binds as its subject."""
    plan_unit: BatchUnit | None = None
    plan_digest: str | None = None
    heads: tuple[str, ...] = ()
    document_key: str
    segment_path: str | None
    state: BatchItemState
    attempt: int
    thread_id: uuid.UUID | None
    """The current attempt's child Thread, once it exists."""
    earlier_attempts: list[StoredAttempt]
    problem: StoredItemProblem
    turns: list[StoredStepTurn]
    usage: StoredUsage
    """The current attempt's usage."""
    earlier_usage: StoredUsage
    """Usage of every earlier attempt, so cost so far counts each paid call once."""
    automatic_requeues: int
    chunk: int | None
    """The change-set chunk its annotations went into, if the batch groups them."""
    started_at: datetime | None
    finished_at: datetime | None
    revision: int
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class BatchItemRecord:
    key: BatchItemKey
    unit: str
    document_key: str
    segment_path: str | None
    state: BatchItemState
    attempt: int
    thread_id: ThreadId | None
    earlier_attempts: tuple[StoredAttempt, ...]
    problem: ItemProblem | None
    turns: tuple[StepTurn, ...]
    usage: UsageSum
    earlier_usage: UsageSum
    automatic_requeues: int
    chunk: int | None
    started_at: datetime | None
    finished_at: datetime | None
    revision: int
    updated_at: datetime

    plan_unit: BatchUnit | None = None
    plan_digest: str | None = None
    heads: tuple[str, ...] = ()

    @property
    def attempt_key(self) -> BatchAttemptKey:
        return self.key.attempt(self.attempt)

    @property
    def total_usage(self) -> UsageSum:
        return self.earlier_usage.merged(self.usage)

    @classmethod
    def of(cls, stored: StoredItem) -> BatchItemRecord:
        return cls(
            key=BatchItemKey(batch_id=BatchId(stored.batch_id), index=stored.index),
            unit=stored.unit,
            plan_unit=stored.plan_unit,
            plan_digest=stored.plan_digest,
            heads=stored.heads,
            document_key=stored.document_key,
            segment_path=stored.segment_path,
            state=stored.state,
            attempt=stored.attempt,
            thread_id=ThreadId(stored.thread_id) if stored.thread_id is not None else None,
            earlier_attempts=tuple(stored.earlier_attempts),
            problem=stored.problem,
            turns=tuple(
                StepTurn(step_key=turn.step_key, turn_id=turn.turn_id, outcome=turn.outcome)
                for turn in stored.turns
            ),
            usage=stored.usage.value(),
            earlier_usage=stored.earlier_usage.value(),
            automatic_requeues=stored.automatic_requeues,
            chunk=stored.chunk,
            started_at=stored.started_at,
            finished_at=stored.finished_at,
            revision=stored.revision,
            updated_at=stored.updated_at,
        )


def stored_turns(turns: Sequence[StepTurn]) -> list[dict[str, object]]:
    return [
        StoredStepTurn(
            step_key=turn.step_key, turn_id=turn.turn_id, outcome=turn.outcome
        ).model_dump(mode="python")
        for turn in turns
    ]


@final
class BatchItemRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(ITEMS_COLLECTION_NAME)

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="batch_index",
                    keys=(
                        ("batch_id", SortDirection.ASCENDING),
                        ("index", SortDirection.ASCENDING),
                    ),
                    unique=True,
                ),
                IndexDefinition(
                    name="batch_state",
                    keys=(
                        ("batch_id", SortDirection.ASCENDING),
                        ("state", SortDirection.ASCENDING),
                    ),
                ),
                IndexDefinition(
                    name="thread",
                    keys=(("thread_id", SortDirection.ASCENDING),),
                    partial_filter={"thread_id": {"$type": "binData"}},
                ),
            ]
        )

    async def insert(self, stored: StoredItem) -> bool:
        """Whether this call inserted it; `False` if it was planned before."""
        return await self._collection.insert_one(stored.to_document()) is InsertOutcome.INSERTED

    async def find(self, key: BatchItemKey) -> BatchItemRecord | None:
        found = await self._collection.find_one({"_id": key.record_id})
        return BatchItemRecord.of(StoredItem.from_document(found)) if found is not None else None

    async def find_by_thread(self, thread_id: ThreadId) -> BatchItemRecord | None:
        found = await self._collection.find_one({"thread_id": thread_id.value})
        return BatchItemRecord.of(StoredItem.from_document(found)) if found is not None else None

    async def count(self, batch_id: BatchId, state: BatchItemState | None = None) -> int:
        query: dict[str, object] = {"batch_id": batch_id.value}
        if state is not None:
            query["state"] = state.value
        return await self._collection.count(query)

    async def counts(self, batch_id: BatchId) -> dict[BatchItemState, int]:
        return {state: await self.count(batch_id, state) for state in BatchItemState}

    async def counts_of(self, batch_ids: Collection[BatchId]) -> dict[BatchId, ItemCounts]:
        """Each batch's items by state, every state named, in one grouped read."""
        found = await self._collection.count_by(
            {"batch_id": {"$in": [batch_id.value for batch_id in batch_ids]}},
            ("batch_id", "state"),
        )
        return {
            batch_id: ItemCounts(
                {state: found.get((batch_id.value, state.value), 0) for state in BatchItemState}
            )
            for batch_id in batch_ids
        }

    async def list_in_states(
        self, batch_id: BatchId, states: Sequence[BatchItemState], *, limit: int | None
    ) -> list[BatchItemRecord]:
        """In index order, so the earliest items start first."""
        found = await self._collection.find_many(
            {"batch_id": batch_id.value, "state": {"$in": [state.value for state in states]}},
            sort=[("index", SortDirection.ASCENDING)],
            limit=limit,
        )
        return [BatchItemRecord.of(StoredItem.from_document(document)) for document in found]

    async def page(
        self,
        batch_id: BatchId,
        *,
        from_index: int,
        limit: int,
        states: Sequence[BatchItemState] | None,
    ) -> list[BatchItemRecord]:
        query: dict[str, object] = {"batch_id": batch_id.value, "index": {"$gte": from_index}}
        if states is not None:
            query["state"] = {"$in": [state.value for state in states]}
        found = await self._collection.find_many(
            query, sort=[("index", SortDirection.ASCENDING)], limit=limit
        )
        return [BatchItemRecord.of(StoredItem.from_document(document)) for document in found]

    async def all_of(self, batch_id: BatchId) -> list[BatchItemRecord]:
        found = await self._collection.find_many(
            {"batch_id": batch_id.value}, sort=[("index", SortDirection.ASCENDING)], limit=None
        )
        return [BatchItemRecord.of(StoredItem.from_document(document)) for document in found]

    async def transition(
        self,
        item: BatchItemRecord,
        event: BatchItemEvent,
        *,
        now: datetime,
        changes: dict[str, object] | None = None,
    ) -> BatchItemRecord | None:
        """Apply `event` if the record is still at `item.revision`; `None` if another task
        wrote first. An event the machine does not allow raises."""
        target = BATCH_ITEM_STATE_MACHINE.apply(item.state, event)
        return await self.update(item, {"state": target.value, **(changes or {})}, now=now)

    async def update(
        self, item: BatchItemRecord, changes: dict[str, object], *, now: datetime
    ) -> BatchItemRecord | None:
        updated = await self._collection.find_one_and_update(
            {"_id": item.key.record_id, "revision": item.revision},
            {"$set": {**changes, "updated_at": now}, "$inc": {"revision": 1}},
        )
        return (
            BatchItemRecord.of(StoredItem.from_document(updated)) if updated is not None else None
        )

    async def assign_chunk(
        self, items: Sequence[BatchItemRecord], chunk: int, now: datetime
    ) -> None:
        """Put done items without a chunk into `chunk`; an item already in one stays."""
        await self._collection.update_many(
            {"_id": {"$in": [item.key.record_id for item in items]}, "chunk": None},
            {"$set": {"chunk": chunk, "updated_at": now}, "$inc": {"revision": 1}},
        )

    async def done_without_chunk(self, batch_id: BatchId) -> list[BatchItemRecord]:
        found = await self._collection.find_many(
            {"batch_id": batch_id.value, "state": BatchItemState.DONE.value, "chunk": None},
            sort=[("index", SortDirection.ASCENDING)],
            limit=None,
        )
        return [BatchItemRecord.of(StoredItem.from_document(document)) for document in found]

    async def in_chunk(self, batch_id: BatchId, chunk: int) -> list[BatchItemRecord]:
        found = await self._collection.find_many(
            {"batch_id": batch_id.value, "chunk": chunk},
            sort=[("index", SortDirection.ASCENDING)],
            limit=None,
        )
        return [BatchItemRecord.of(StoredItem.from_document(document)) for document in found]
