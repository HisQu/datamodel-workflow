"""The stored records the erasure of Runs reads and removes beyond those `RunRecords` removes
(F158 part 3): the sub-Runs their batches started, the batches themselves, the Runs' live
hosting records, what names them elsewhere, and each erasure's operation record, its audit
(operation.py)."""

from __future__ import annotations

import re
import uuid
from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import BatchId, ChangeSetId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.documents import InsertOutcome, SortDirection
from dmw.threads.batches.persistence.batches import BATCHES_COLLECTION_NAME
from dmw.threads.batches.persistence.chunks import CHUNKS_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from dmw.threads.memories.persistence.memories import MEMORIES_COLLECTION_NAME
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.persistence.last_hosts import LAST_HOSTS_COLLECTION_NAME, LAST_PCS_COLLECTION_NAME
from dmw.threads.persistence.maintained_rebuilds import MAINTAINED_REBUILDS_COLLECTION_NAME
from dmw.threads.persistence.sessions_offers import OFFERS_COLLECTION_NAME, SESSIONS_COLLECTION_NAME
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from dmw.threads.persistence.turns import TURNS_COLLECTION_NAME
from dmw.threads.run_erasure.operation import (
    ErasureKeptKind,
    ErasureOperation,
    ErasureState,
    require_transition,
)
from dmw.threads.run_removal.persistence.records import OWN_RECORDS, named_elsewhere

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.run_erasure.operation import Kept

ERASURES_COLLECTION_NAME: Final = "threads_run_erasures"
LIVE_RECORDS: Final = (
    LAST_HOSTS_COLLECTION_NAME,
    LAST_PCS_COLLECTION_NAME,
    SESSIONS_COLLECTION_NAME,
    OFFERS_COLLECTION_NAME,
)
"""A Run's own live hosting records, by `thread_id`: who hosted it last, its agent sessions."""


@final
class ErasureRecords:
    __slots__ = ("_connection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._connection = connection

    async def in_project(
        self, project_id: ProjectId, thread_ids: Sequence[ThreadId]
    ) -> list[ThreadId]:
        """Those of the Runs the project holds."""
        found = await self._collection(THREADS_COLLECTION_NAME).find_many(
            {"_id": {"$in": [t.value for t in thread_ids]}, "project_id": project_id.value},
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
            fields=("_id",),
        )
        return [ThreadId(uuid.UUID(str(document["_id"]))) for document in found]

    async def started_by(
        self, thread_ids: Sequence[ThreadId]
    ) -> tuple[list[BatchId], list[ThreadId]]:
        """The batches these Runs' steps started (`parent.thread_id`), and the Runs their items
        ran, all attempts; again for those Runs, down to the last."""
        batches: list[BatchId] = []
        runs: list[ThreadId] = []
        parents = list(thread_ids)
        while parents:
            found = await self._collection(BATCHES_COLLECTION_NAME).find_many(
                {"parent.thread_id": {"$in": [str(parent) for parent in parents]}},
                sort=(("_id", SortDirection.ASCENDING),),
                limit=None,
                fields=("_id",),
            )
            new_batches = [BatchId(uuid.UUID(str(document["_id"]))) for document in found]
            batches.extend(new_batches)
            items = await self._collection(ITEMS_COLLECTION_NAME).find_many(
                {"batch_id": {"$in": [batch.value for batch in new_batches]}},
                sort=(("_id", SortDirection.ASCENDING),),
                limit=None,
                fields=("thread_id", "earlier_attempts"),
            )
            parents = sorted(
                {
                    ThreadId(value)
                    for item in items
                    for value in _item_runs(item)
                    if ThreadId(value) not in runs and ThreadId(value) not in thread_ids
                },
                key=str,
            )
            runs.extend(parents)
        return batches, runs

    async def counts(
        self, thread_ids: Sequence[ThreadId], batches: Sequence[BatchId]
    ) -> dict[str, int]:
        """How many records of each kind the erasure removes, beyond the Runs themselves."""
        values = [thread_id.value for thread_id in thread_ids]
        by_run: Document = {"thread_id": {"$in": values}}
        by_batch: Document = {"batch_id": {"$in": [batch.value for batch in batches]}}
        return {
            **{name: await self._count(name, by_run) for name in (*OWN_RECORDS, *LIVE_RECORDS)},
            ITEMS_COLLECTION_NAME: await self._count(ITEMS_COLLECTION_NAME, by_batch),
            CHUNKS_COLLECTION_NAME: await self._count(CHUNKS_COLLECTION_NAME, by_batch),
        }

    async def turn_ids(self, thread_ids: Sequence[ThreadId]) -> list[str]:
        """The Runs' turns, whose tool uploads go with them."""
        found = await self._collection(TURNS_COLLECTION_NAME).find_many(
            {"thread_id": {"$in": [thread_id.value for thread_id in thread_ids]}},
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
            fields=("_id",),
        )
        return [str(document["_id"]) for document in found]

    async def built_on(
        self, thread_ids: Sequence[ThreadId], batches: Sequence[BatchId]
    ) -> dict[ErasureKeptKind, list[str]]:
        """What people or agents built on these Runs from outside them, by kind, each by ID:
        a fork, a memory kept from them or quoting them, and a record that names them, as
        `<collection>/<id>`."""
        values = [thread_id.value for thread_id in thread_ids]
        texts = "|".join(re.escape(str(thread_id)) for thread_id in thread_ids)
        entry_of_them = re.compile(f"^(?:{texts})#")
        found = {
            ErasureKeptKind.FORKS: await self._ids(
                THREADS_COLLECTION_NAME,
                {"parent_thread_id": {"$in": values}, "_id": {"$nin": values}},
            ),
            ErasureKeptKind.MEMORIES: await self._ids(
                MEMORIES_COLLECTION_NAME,
                {
                    "$or": [
                        {"attached_to.thread_id": {"$in": values}},
                        {"sources.entry": entry_of_them},
                    ]
                },
            ),
            ErasureKeptKind.NAMED_ELSEWHERE: [
                f"{name}/{found_id}"
                for name, query in named_elsewhere(thread_ids, own_batches=batches)
                for found_id in await self._ids(name, query)
            ],
        }
        return {kind: ids for kind, ids in found.items() if ids}

    async def naming_proposals(
        self,
        change_set_ids: Sequence[ChangeSetId],
        thread_ids: Sequence[ThreadId],
        batches: Sequence[BatchId],
    ) -> list[str]:
        """Module C's records that name these change sets and do not go with the Runs, as
        `<collection>/<id>`: another Thread's entry (a tool call's arguments or result, a notice,
        a reviewed input) or open review step, another batch's chunk,
        or a maintained rebuild. Each keeps the change set, and with it the Runs."""
        if not change_set_ids:
            return []
        uuids = [change_set_id.value for change_set_id in change_set_ids]
        texts = [str(change_set_id) for change_set_id in change_set_ids]
        runs = [thread_id.value for thread_id in thread_ids]
        queries: list[tuple[str, Document]] = [
            (
                ENTRIES_COLLECTION_NAME,
                {
                    "thread_id": {"$nin": runs},
                    "$or": [
                        {path: {"$in": texts}}
                        for path in (
                            "payload.change_set_id",
                            "payload.arguments.change_set_id",
                            "payload.output.change_set_id",
                            "payload.result.change_set_id",
                            "payload.inputs.value.change_set_id",
                        )
                    ],
                },
            ),
            (
                THREADS_COLLECTION_NAME,
                {"_id": {"$nin": runs}, "open_human_step_change_set": {"$in": texts}},
            ),
            (
                CHUNKS_COLLECTION_NAME,
                {
                    "batch_id": {"$nin": [batch.value for batch in batches]},
                    "change_set_id": {"$in": uuids},
                },
            ),
            (MAINTAINED_REBUILDS_COLLECTION_NAME, {"change_set_id": {"$in": uuids}}),
        ]
        return [
            f"{name}/{found_id}"
            for name, query in queries
            for found_id in await self._ids(name, query)
        ]

    async def remove_live_records(self, thread_id: ThreadId) -> None:
        for name in LIVE_RECORDS:
            await self._collection(name).delete_many({"thread_id": thread_id.value})

    async def remove_batches(self, batches: Sequence[BatchId]) -> None:
        """The batches, their items and their chunks; the batch record first, so no read finds
        a batch whose parts are going."""
        values = [batch.value for batch in batches]
        await self._collection(BATCHES_COLLECTION_NAME).delete_many({"_id": {"$in": values}})
        for name in (ITEMS_COLLECTION_NAME, CHUNKS_COLLECTION_NAME):
            await self._collection(name).delete_many({"batch_id": {"$in": values}})

    async def start(self, operation: ErasureOperation) -> ErasureOperation:
        """The operation stored for its digest: this one, or the one a call stored before."""
        erasures = self._collection(ERASURES_COLLECTION_NAME)
        if await erasures.insert_one(_document(operation)) is InsertOutcome.INSERTED:
            return operation
        stored = await self.find(operation.digest)
        if stored is None:  # pragma: no cover - a duplicate key names a stored document
            message = "An erasure's record is gone."
            raise DmwError(ErrorCode.INTERNAL_ERROR, message)
        return stored

    async def find(self, digest: str) -> ErasureOperation | None:
        found = await self._collection(ERASURES_COLLECTION_NAME).find_one({"_id": digest})
        return None if found is None else _operation(found)

    async def move(
        self,
        operation: ErasureOperation,
        to: ErasureState,
        *,
        kept: Kept | None = None,
    ) -> ErasureOperation:
        """The operation in state `to`, written only from its current state, with what kept
        it for a refusal; `CONTENT_VERSION_CONFLICT` if another call moved it first."""
        require_transition(operation.state, to)
        moved = replace(operation, state=to, kept=operation.kept if kept is None else kept)
        document = _document(moved)
        changed = {name: document[name] for name in ("state", "kept")}
        if not await self._collection(ERASURES_COLLECTION_NAME).update_one(
            {"_id": operation.digest, "state": operation.state.value}, {"$set": changed}
        ):
            message = "Another call moved this erasure on; nothing more was done."
            raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, message)
        return moved

    async def closing(self, operation: ErasureOperation, run: ThreadId) -> ErasureOperation:
        """Record that this erasure closes `run`, before it does (Sol r2 S9)."""
        await self._collection(ERASURES_COLLECTION_NAME).update_one(
            {"_id": operation.digest}, {"$addToSet": {"closed": run.value}}
        )
        return replace(operation, closed=(*operation.closed, run))

    async def not_closed(self, operation: ErasureOperation, run: ThreadId) -> ErasureOperation:
        """Withdraw `closing` for a close that did not happen."""
        await self._collection(ERASURES_COLLECTION_NAME).update_one(
            {"_id": operation.digest}, {"$pull": {"closed": run.value}}
        )
        return replace(operation, closed=tuple(r for r in operation.closed if r != run))

    async def fenced(
        self, operation: ErasureOperation, run: ThreadId, last_entry: int
    ) -> ErasureOperation:
        """Record `run`'s last entry once it is closed."""
        await self._collection(ERASURES_COLLECTION_NAME).update_one(
            {"_id": operation.digest}, {"$set": {f"fenced.{run}": last_entry}}
        )
        return replace(operation, fenced={**operation.fenced, run: last_entry})

    async def entry_numbers(self, thread_ids: Sequence[ThreadId]) -> list[tuple[str, int]]:
        found = await self._collection(ENTRIES_COLLECTION_NAME).find_many(
            {"thread_id": {"$in": [thread_id.value for thread_id in thread_ids]}},
            sort=(("thread_id", SortDirection.ASCENDING), ("number", SortDirection.ASCENDING)),
            limit=None,
            fields=("thread_id", "number"),
        )
        return [
            (str(entry["thread_id"]), number)
            for entry in found
            if isinstance(number := entry.get("number"), int)
        ]

    def _collection(self, name: str) -> DocumentCollection:
        return self._connection.document_collection(name)

    async def _count(self, name: str, query: Document) -> int:
        return await self._collection(name).count(query)

    async def _ids(self, name: str, query: Document) -> list[str]:
        found = await self._collection(name).find_many(
            query, sort=(("_id", SortDirection.ASCENDING),), limit=None, fields=("_id",)
        )
        return [str(document["_id"]) for document in found]


class _StoredErasure(BaseModel):
    """An operation as `_document` stores it."""

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)
    id: str = Field(alias="_id")
    project_id: uuid.UUID
    by: uuid.UUID
    started_at: datetime
    backup: str | None
    state: ErasureState
    roots: tuple[uuid.UUID, ...]
    sub_runs: tuple[uuid.UUID, ...]
    batches: tuple[uuid.UUID, ...]
    results: tuple[str, ...]
    turns: tuple[str, ...]
    records: dict[str, int]
    boundary: dict[uuid.UUID, int]
    proposals: tuple[str, ...] = ()
    closed: tuple[uuid.UUID, ...] = ()
    fenced: dict[uuid.UUID, int] = {}
    kept: dict[ErasureKeptKind, tuple[str, ...]] = {}


def _document(operation: ErasureOperation) -> Document:
    return {
        "_id": operation.digest,
        "project_id": operation.project_id.value,
        "by": operation.by.value,
        "started_at": operation.started_at,
        "backup": operation.backup,
        "state": operation.state.value,
        "roots": [run.value for run in operation.roots],
        "sub_runs": [run.value for run in operation.sub_runs],
        "batches": [batch.value for batch in operation.batches],
        "results": list(operation.results),
        "turns": list(operation.turns),
        "records": dict(operation.records),
        "boundary": {str(run): number for run, number in operation.boundary.items()},
        "proposals": list(operation.proposals),
        "closed": [run.value for run in operation.closed],
        "fenced": {str(run): number for run, number in operation.fenced.items()},
        "kept": {kind.value: list(ids) for kind, ids in operation.kept.items()},
    }


def _operation(document: Document) -> ErasureOperation:
    stored = _StoredErasure.model_validate(document)
    return ErasureOperation(
        digest=stored.id,
        project_id=ProjectId(stored.project_id),
        by=UserId(stored.by),
        started_at=stored.started_at,
        backup=stored.backup,
        state=stored.state,
        roots=tuple(ThreadId(run) for run in stored.roots),
        sub_runs=tuple(ThreadId(run) for run in stored.sub_runs),
        batches=tuple(BatchId(batch) for batch in stored.batches),
        results=stored.results,
        turns=stored.turns,
        records=stored.records,
        boundary={ThreadId(run): number for run, number in stored.boundary.items()},
        proposals=stored.proposals,
        closed=tuple(ThreadId(run) for run in stored.closed),
        fenced={ThreadId(run): number for run, number in stored.fenced.items()},
        kept=stored.kept,
    )


def _item_runs(item: Document) -> list[uuid.UUID]:
    runs = [item.get("thread_id")]
    attempts = item.get("earlier_attempts")
    if isinstance(attempts, list):
        runs.extend(attempt.get("thread_id") for attempt in attempts if isinstance(attempt, dict))
    return [run for run in runs if isinstance(run, uuid.UUID)]
