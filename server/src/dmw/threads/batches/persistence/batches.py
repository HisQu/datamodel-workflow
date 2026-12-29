"""`threads_batches`: one record per batch run (workflows.md, As built: batch runs).

The record moves only along the batch state machine, by conditional updates on the
state and revision the writer read (architecture audit RC-2): of two tasks that decide at
once, one writes and the other reloads.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue, TypeAdapter

from dmw.content.public.corpus import SourceScope
from dmw.content.public.process import AboxBatchContent, BatchPlanContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ConnectorId, ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.batches.domain.parent import ParentStep
from dmw.threads.batches.domain.settings import BatchSettings
from dmw.threads.batches.domain.source import PLAN_DOCUMENTS_PATH, PlanBatchSource
from dmw.threads.batches.domain.states import (
    BATCH_STATE_MACHINE,
    BatchEvent,
    BatchState,
    PauseReason,
)
from dmw.threads.domain.settings import ThreadSettings

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

BATCHES_COLLECTION_NAME: Final = "threads_batches"
SCOPE_ADAPTER: Final[TypeAdapter[SourceScope]] = TypeAdapter(SourceScope)


class StoredBatch(StoredDocument):
    batch_id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    title: str
    created_by: uuid.UUID
    """The starter: the host of every child Thread, on whose connector they run (C-3)."""
    creation_key: str | None
    created_at: datetime
    connector_id: uuid.UUID
    workflow: str
    content_version: str
    corpus_version: str
    scope: dict[str, JsonValue] | None
    plan_source: PlanBatchSource | None = None
    plan: BatchPlanContent | None = None
    assemblies: tuple[AboxBatchContent, ...] = ()
    parent: ParentStep | None = None
    """The Workflow step that runs this batch and waits for it (E4); absent otherwise."""
    pilot: uuid.UUID | None = None
    """The earlier batch that vetted a large batch's Workflow and model (R10)."""
    child_inputs: dict[str, JsonValue] = Field(default_factory=dict)
    """What every child Run starts with as its Workflow inputs, by name (R4)."""
    scope_digest: str
    unit_count: int
    settings: dict[str, JsonValue]
    thread_settings: dict[str, JsonValue]
    state: BatchState
    pause_reason: PauseReason | None
    held_until: datetime | None
    consecutive_failures: int = 0
    revision: int
    started_at: datetime | None
    finished_at: datetime | None
    updated_at: datetime


class ListedBatch(StoredDocument):
    """The fields of a `StoredBatch` that a project's list shows, read without its plan."""

    batch_id: uuid.UUID = Field(alias="_id")
    title: str
    created_by: uuid.UUID
    created_at: datetime
    workflow: str
    unit_count: int
    state: BatchState
    pause_reason: PauseReason | None


_PLAN_DOCUMENTS: Final[Document] = {
    "$reduce": {
        "input": {"$ifNull": [f"${PLAN_DOCUMENTS_PATH}", []]},
        "initialValue": [],
        "in": {"$setUnion": ["$$value", "$$this"]},
    }
}
_SEVERAL_DOCUMENTS: Final[Document] = {
    "$or": [{"unit_count": {"$gt": 1}}, {"$expr": {"$gt": [{"$size": _PLAN_DOCUMENTS}, 1]}}]
}
"""A batch, not a Run's own step on one document: more than one unit, or a plan that takes more
than one document, each counted once (without a plan, none)."""


@dataclass(frozen=True, slots=True)
class BatchRecord:
    batch_id: BatchId
    project_id: ProjectId
    title: str
    created_by: UserId
    creation_key: str | None
    created_at: datetime
    connector_id: ConnectorId
    workflow: str
    content_version: str
    corpus_version: str
    scope: SourceScope | None
    scope_digest: str
    unit_count: int
    settings: BatchSettings
    thread_settings: ThreadSettings
    state: BatchState
    pause_reason: PauseReason | None
    held_until: datetime | None
    consecutive_failures: int
    revision: int
    started_at: datetime | None
    finished_at: datetime | None
    updated_at: datetime

    plan_source: PlanBatchSource | None = None
    plan: BatchPlanContent | None = None
    assemblies: tuple[AboxBatchContent, ...] = ()
    parent: ParentStep | None = None
    pilot: BatchId | None = None
    child_inputs: Mapping[str, JsonValue] = field(default_factory=dict)

    @property
    def plan_digest(self) -> str | None:
        return self.plan.plan_digest if self.plan else None

    @classmethod
    def of(cls, stored: StoredBatch) -> BatchRecord:
        return cls(
            batch_id=BatchId(stored.batch_id),
            project_id=ProjectId(stored.project_id),
            title=stored.title,
            created_by=UserId(stored.created_by),
            creation_key=stored.creation_key,
            created_at=stored.created_at,
            connector_id=ConnectorId(stored.connector_id),
            workflow=stored.workflow,
            content_version=stored.content_version,
            corpus_version=stored.corpus_version,
            scope=SCOPE_ADAPTER.validate_python(stored.scope) if stored.scope is not None else None,
            plan_source=stored.plan_source,
            plan=stored.plan,
            assemblies=stored.assemblies,
            parent=stored.parent,
            pilot=BatchId(stored.pilot) if stored.pilot is not None else None,
            child_inputs=stored.child_inputs,
            scope_digest=stored.scope_digest,
            unit_count=stored.unit_count,
            settings=BatchSettings.model_validate(stored.settings),
            thread_settings=ThreadSettings.model_validate(stored.thread_settings),
            state=stored.state,
            pause_reason=stored.pause_reason,
            held_until=stored.held_until,
            consecutive_failures=stored.consecutive_failures,
            revision=stored.revision,
            started_at=stored.started_at,
            finished_at=stored.finished_at,
            updated_at=stored.updated_at,
        )


def scope_document(scope: SourceScope) -> dict[str, JsonValue]:
    dumped = SCOPE_ADAPTER.dump_python(scope, mode="json", by_alias=True)
    if not isinstance(dumped, dict):
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A source scope is not a JSON object.")
    return dumped


@final
class BatchRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            BATCHES_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="creator_creation_key",
                    keys=(
                        ("created_by", SortDirection.ASCENDING),
                        ("creation_key", SortDirection.ASCENDING),
                    ),
                    unique=True,
                    partial_filter={"creation_key": {"$type": "string"}},
                ),
                IndexDefinition(
                    name="project_recent",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("created_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(name="state", keys=(("state", SortDirection.ASCENDING),)),
            ]
        )

    async def insert(self, stored: StoredBatch) -> BatchRecord:
        """Insert the record; with a creation key used before, the record made then."""
        if await self._collection.insert_one(stored.to_document()) is InsertOutcome.INSERTED:
            return BatchRecord.of(stored)
        if stored.creation_key is not None:
            found = await self._collection.find_one(
                {"created_by": stored.created_by, "creation_key": stored.creation_key}
            )
            if found is not None:
                return BatchRecord.of(StoredBatch.from_document(found))
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A new batch's ID was taken.")

    async def find(self, batch_id: BatchId) -> BatchRecord | None:
        found = await self._collection.find_one({"_id": batch_id.value})
        return BatchRecord.of(StoredBatch.from_document(found)) if found is not None else None

    async def exists(self, batch_id: BatchId) -> bool:
        return await self._collection.count({"_id": batch_id.value}) > 0

    async def transition(
        self,
        batch: BatchRecord,
        event: BatchEvent,
        *,
        now: datetime,
        changes: dict[str, object] | None = None,
    ) -> BatchRecord | None:
        """Apply `event` if the record is still at `batch.revision`; `None` if another task
        wrote first. An event the machine does not allow raises."""
        target = BATCH_STATE_MACHINE.apply(batch.state, event)
        return await self.update(batch, {"state": target.value, **(changes or {})}, now=now)

    async def update(
        self, batch: BatchRecord, changes: dict[str, object], *, now: datetime
    ) -> BatchRecord | None:
        """Change fields if the record is still at `batch.revision`; `None` otherwise."""
        updated = await self._collection.find_one_and_update(
            {"_id": batch.batch_id.value, "revision": batch.revision},
            {"$set": {**changes, "updated_at": now}, "$inc": {"revision": 1}},
        )
        return BatchRecord.of(StoredBatch.from_document(updated)) if updated is not None else None

    async def find_by_creation_key(self, creation_key: str) -> BatchRecord | None:
        """The batch a creation key named, whoever started it."""
        found = await self._collection.find_one({"creation_key": creation_key})
        return BatchRecord.of(StoredBatch.from_document(found)) if found is not None else None

    async def link_parent(
        self, batch_id: BatchId, parent: ParentStep, *, now: datetime
    ) -> BatchRecord | None:
        """Hand a step turn's claim to the batch, unless it holds a newer claim already, on
        this turn or a later run of the step: fencing tokens only grow, so a stalled holder
        never takes the batch back. `None` when it does."""
        updated = await self._collection.find_one_and_update(
            {
                "_id": batch_id.value,
                "$or": [{"parent": None}, {"parent.token": {"$lte": parent.token}}],
            },
            {
                "$set": {"parent": parent.model_dump(mode="python"), "updated_at": now},
                "$inc": {"revision": 1},
            },
        )
        return BatchRecord.of(StoredBatch.from_document(updated)) if updated is not None else None

    async def note_item_finished(self, batch_id: BatchId, *, failed: bool, now: datetime) -> None:
        """Count failed items in a row; a done item ends the run. Atomic, whatever the
        revision, because items finish independently of the batch's own writes."""
        change: dict[str, object] = (
            {"$inc": {"consecutive_failures": 1, "revision": 1}, "$set": {"updated_at": now}}
            if failed
            else {"$set": {"consecutive_failures": 0, "updated_at": now}, "$inc": {"revision": 1}}
        )
        await self._collection.update_one({"_id": batch_id.value}, change)

    async def list_in_states(self, states: tuple[BatchState, ...]) -> list[BatchRecord]:
        found = await self._collection.find_many(
            {"state": {"$in": [state.value for state in states]}},
            sort=[("created_at", SortDirection.ASCENDING)],
            limit=None,
        )
        return [BatchRecord.of(StoredBatch.from_document(document)) for document in found]

    async def list_of_project(
        self, project_id: ProjectId, *, started_by: UserId | None, limit: int
    ) -> list[BatchRecord]:
        """The project's batches, newest first; with `started_by`, only that person's."""
        query: dict[str, object] = {"project_id": project_id.value}
        if started_by is not None:
            query["created_by"] = started_by.value
        found = await self._collection.find_many(
            query,
            sort=[("created_at", SortDirection.DESCENDING)],
            limit=limit,
        )
        return [BatchRecord.of(StoredBatch.from_document(document)) for document in found]

    async def list_of_several_documents(
        self, project_id: ProjectId, *, started_by: UserId | None
    ) -> list[ListedBatch]:
        """The project's batches that take several documents, newest first by creation, then ID;
        with `started_by`, only that person's. All of them in one read, so each has one state
        in whatever the caller makes of the list."""
        query: Document = {"project_id": project_id.value, **_SEVERAL_DOCUMENTS}
        if started_by is not None:
            query["created_by"] = started_by.value
        fields = [field.alias or name for name, field in ListedBatch.model_fields.items()]
        found = await self._collection.find_many(query, sort=(), limit=None, fields=fields)
        return sorted(
            map(ListedBatch.from_document, found),
            key=lambda batch: (batch.created_at, batch.batch_id),
            reverse=True,
        )

    async def plan_document_counts(self, batch_ids: Sequence[BatchId]) -> dict[BatchId, int]:
        """How many documents each batch's plan takes, each counted once. A scope batch is left
        out: its record holds its scope, not the documents its units resolved to."""
        found = await self._collection.find_many(
            {"_id": {"$in": [batch_id.value for batch_id in batch_ids]}, "plan": {"$ne": None}},
            sort=(),
            limit=None,
            fields=(PLAN_DOCUMENTS_PATH,),
        )
        path = PLAN_DOCUMENTS_PATH.split(".")
        return {
            BatchId.parse(str(document["_id"])): len(set(_values_at(document, path)))
            for document in found
        }


def _values_at(value: object, path: Sequence[str]) -> Iterator[object]:
    """What a stored document holds at a path, through every list on the way."""
    if isinstance(value, list):
        for entry in value:
            yield from _values_at(entry, path)
    elif not path:
        yield value
    elif isinstance(value, dict):
        yield from _values_at(value.get(path[0]), path[1:])
