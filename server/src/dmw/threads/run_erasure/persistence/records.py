"""The stored records the erasure of Runs reads and removes beyond those `RunRecords` removes
(F158 part 3): the sub-Runs their batches started, the batches themselves, the Runs' live
hosting records, what names them elsewhere, and the one audit record each erasure leaves."""

from __future__ import annotations

import re
import uuid
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import BatchId, ThreadId
from dmw.kernel.persistence.documents import SortDirection
from dmw.threads.batches.persistence.batches import BATCHES_COLLECTION_NAME
from dmw.threads.batches.persistence.chunks import CHUNKS_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from dmw.threads.memories.persistence.memories import MEMORIES_COLLECTION_NAME
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.persistence.last_hosts import LAST_HOSTS_COLLECTION_NAME, LAST_PCS_COLLECTION_NAME
from dmw.threads.persistence.sessions_offers import OFFERS_COLLECTION_NAME, SESSIONS_COLLECTION_NAME
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from dmw.threads.persistence.turns import TURNS_COLLECTION_NAME
from dmw.threads.run_removal.persistence.records import OWN_RECORDS, named_elsewhere

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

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
    ) -> dict[str, list[str]]:
        """What people or agents built on these Runs from outside them, by kind, each by ID:
        a fork, a memory kept from them or quoting them, and a record that names them."""
        values = [thread_id.value for thread_id in thread_ids]
        texts = "|".join(re.escape(str(thread_id)) for thread_id in thread_ids)
        entry_of_them = re.compile(f"^(?:{texts})#")
        found = {
            "forks": await self._ids(
                THREADS_COLLECTION_NAME,
                {"parent_thread_id": {"$in": values}, "_id": {"$nin": values}},
            ),
            "memories": await self._ids(
                MEMORIES_COLLECTION_NAME,
                {
                    "$or": [
                        {"attached_to.thread_id": {"$in": values}},
                        {"sources.entry": entry_of_them},
                    ]
                },
            ),
        }
        for name, query in named_elsewhere(thread_ids, own_batches=batches):
            found[f"named in {name}"] = await self._ids(name, query)
        return {kind: ids for kind, ids in found.items() if ids}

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

    async def record_erasure(self, record: Document) -> None:
        await self._collection(ERASURES_COLLECTION_NAME).insert_one({"_id": uuid.uuid4(), **record})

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


def _item_runs(item: Document) -> list[uuid.UUID]:
    runs = [item.get("thread_id")]
    attempts = item.get("earlier_attempts")
    if isinstance(attempts, list):
        runs.extend(attempt.get("thread_id") for attempt in attempts if isinstance(attempt, dict))
    return [run for run in runs if isinstance(run, uuid.UUID)]
