"""The stored records that belong only to one Run, which `run_removal/service.py` removes, and
those outside it that people or agents built on it, which keep it.

Its Thread record goes first, so no read finds a Run whose log is going; then its entries,
turns, kept HTML pages and people's placements of it; and, last, its import record, so a removal
cut short is found again by that record and finished. A pin order's entry for a removed pin is
ignored when read and dropped by the next order (`PinOrderRepository`).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import ThreadId
from dmw.kernel.persistence.documents import SortDirection
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads.batches.persistence.batches import BATCHES_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from dmw.threads.memories.persistence.memories import MEMORIES_COLLECTION_NAME
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.persistence.html_pages import HTML_PAGES_COLLECTION_NAME
from dmw.threads.persistence.imports import IMPORTS_COLLECTION_NAME
from dmw.threads.persistence.last_hosts import LAST_HOSTS_COLLECTION_NAME, LAST_PCS_COLLECTION_NAME
from dmw.threads.persistence.placements import PLACEMENTS_COLLECTION_NAME
from dmw.threads.persistence.sessions_offers import OFFERS_COLLECTION_NAME, SESSIONS_COLLECTION_NAME
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from dmw.threads.persistence.turns import TURNS_COLLECTION_NAME

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import BatchId, ProjectId
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

OWN_RECORDS: Final = (
    ENTRIES_COLLECTION_NAME,
    TURNS_COLLECTION_NAME,
    HTML_PAGES_COLLECTION_NAME,
    PLACEMENTS_COLLECTION_NAME,
)
"""Records that belong only to one Thread, by its `thread_id`."""
LIVE_RECORDS: Final = (
    LAST_HOSTS_COLLECTION_NAME,
    LAST_PCS_COLLECTION_NAME,
    SESSIONS_COLLECTION_NAME,
    OFFERS_COLLECTION_NAME,
)
"""A Run's own live hosting records, by `thread_id`, which it gets only once someone hosts it
live: who hosted it last, its agent sessions."""


def named_elsewhere(
    project_id: ProjectId,
    thread_ids: Sequence[ThreadId],
    *,
    own_batches: Sequence[BatchId],
    batches: Sequence[object],
) -> list[tuple[str, Document]]:
    """Queries for the project's records outside these Runs that name them or their entries:
    another Thread's entry or start bindings, a batch but `own_batches`, or an item of its
    `batches` (an item stores no project). Each is a reason to keep the Runs; a record of
    another project never is."""
    values = [thread_id.value for thread_id in thread_ids]
    texts = [str(thread_id) for thread_id in thread_ids]
    entry_of_them = re.compile("^(?:" + "|".join(re.escape(text) for text in texts) + ")#")
    return [
        (
            ENTRIES_COLLECTION_NAME,
            {
                "project_id": project_id.value,
                "thread_id": {"$nin": values},
                "$or": [
                    {"payload.mentions.entry": entry_of_them},
                    {"payload.bindings.context_outputs": entry_of_them},
                    {"payload.correction_base.result_ref": entry_of_them},
                    {"payload.concerns.thread_id": {"$in": texts}},
                ],
            },
        ),
        (
            THREADS_COLLECTION_NAME,
            {
                "project_id": project_id.value,
                "_id": {"$nin": values},
                "start_intent.bindings.context_outputs": entry_of_them,
            },
        ),
        (
            BATCHES_COLLECTION_NAME,
            {
                "project_id": project_id.value,
                "_id": {"$nin": [batch.value for batch in own_batches]},
                "$or": [
                    {"plan_source.reference": entry_of_them},
                    {"assemblies.part_outputs": entry_of_them},
                ],
            },
        ),
        (
            ITEMS_COLLECTION_NAME,
            {
                "batch_id": {"$in": batches},
                "$or": [
                    {"thread_id": {"$in": values}},
                    {"earlier_attempts.thread_id": {"$in": values}},
                ],
            },
        ),
    ]


@final
class RunRecords:
    __slots__ = ("_connection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._connection = connection

    async def remove(self, thread_id: ThreadId) -> None:
        """Every record that belongs only to the Run: its Thread record first, its import
        record last. Removing what is already gone is no error."""
        value = thread_id.value
        await self._collection(THREADS_COLLECTION_NAME).delete_many({"_id": value})
        for name in OWN_RECORDS:
            await self._collection(name).delete_many({"thread_id": value})
        await self._collection(IMPORTS_COLLECTION_NAME).delete_many({"_id": value})

    async def built_on(
        self, project_id: ProjectId, thread_ids: Sequence[ThreadId], own_batches: Sequence[BatchId]
    ) -> tuple[list[str], list[str], list[str]]:
        """Module C's records of the project outside these Runs that people or agents built on
        them, each by ID: the forks, the memories kept in them or quoting them, and the records
        that name them (`named_elsewhere`) as `<collection>/<id>`, but those of `own_batches`
        (batches the Runs' own steps started)."""
        in_project: Document = {"project_id": project_id.value}
        values = [thread_id.value for thread_id in thread_ids]
        texts = "|".join(re.escape(str(thread_id)) for thread_id in thread_ids)
        entry_of_them = re.compile(f"^(?:{texts})#")
        forks = await self._ids(
            THREADS_COLLECTION_NAME,
            {**in_project, "parent_thread_id": {"$in": values}, "_id": {"$nin": values}},
        )
        memories = await self._ids(
            MEMORIES_COLLECTION_NAME,
            {
                **in_project,
                "$or": [
                    {"attached_to.thread_id": {"$in": values}},
                    {"sources.entry": entry_of_them},
                ],
            },
        )
        batches = await self._collection(BATCHES_COLLECTION_NAME).find_many(
            {**in_project, "_id": {"$nin": [batch.value for batch in own_batches]}},
            sort=(),
            limit=None,
            fields=("_id",),
        )
        queries = named_elsewhere(
            project_id, thread_ids, own_batches=own_batches, batches=[b["_id"] for b in batches]
        )
        named = [
            f"{name}/{found_id}"
            for name, query in queries
            for found_id in await self._ids(name, query)
        ]
        return forks, memories, named

    async def entries(self, thread_ids: Sequence[ThreadId]) -> list[ThreadEntryRef]:
        """The Runs' own entries, by Run, then number."""
        found = await self._collection(ENTRIES_COLLECTION_NAME).find_many(
            {"thread_id": {"$in": [thread_id.value for thread_id in thread_ids]}},
            sort=(("thread_id", SortDirection.ASCENDING), ("number", SortDirection.ASCENDING)),
            limit=None,
            fields=("thread_id", "number"),
        )
        return [
            ThreadEntryRef(ThreadId.parse(str(entry["thread_id"])), number)
            for entry in found
            if isinstance(number := entry.get("number"), int)
        ]

    def _collection(self, name: str) -> DocumentCollection:
        return self._connection.document_collection(name)

    async def _ids(self, name: str, query: Document) -> list[str]:
        found = await self._collection(name).find_many(
            query, sort=(("_id", SortDirection.ASCENDING),), limit=None, fields=("_id",)
        )
        return [str(document["_id"]) for document in found]
