"""The stored records that belong only to one Run, which `run_removal/service.py` removes.

Its Thread record goes first, so no read finds a Run whose log is going; then its entries,
turns, kept HTML pages and people's placements of it; and, last, its import record, so a removal
cut short is found again by that record and finished. A pin order's entry for a removed pin is
ignored when read and dropped by the next order (`PinOrderRepository`).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final, final

from dmw.threads.batches.persistence.batches import BATCHES_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.persistence.html_pages import HTML_PAGES_COLLECTION_NAME
from dmw.threads.persistence.imports import IMPORTS_COLLECTION_NAME
from dmw.threads.persistence.placements import PLACEMENTS_COLLECTION_NAME
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from dmw.threads.persistence.turns import TURNS_COLLECTION_NAME

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import BatchId, ThreadId
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

OWN_RECORDS: Final = (
    ENTRIES_COLLECTION_NAME,
    TURNS_COLLECTION_NAME,
    HTML_PAGES_COLLECTION_NAME,
    PLACEMENTS_COLLECTION_NAME,
)
"""Records that belong only to one Thread, by its `thread_id`."""


def named_elsewhere(
    thread_ids: Sequence[ThreadId], *, own_batches: Sequence[BatchId] = ()
) -> list[tuple[str, Document]]:
    """Queries for records outside these Runs that name them or their entries: another
    Thread's entry or start bindings, a batch, or a batch item, but those of `own_batches`
    (batches the Runs' own steps started). Each is a reason to keep the Runs."""
    values = [thread_id.value for thread_id in thread_ids]
    texts = [str(thread_id) for thread_id in thread_ids]
    entry_of_them = re.compile("^(?:" + "|".join(re.escape(text) for text in texts) + ")#")
    batches = [batch.value for batch in own_batches]
    not_own: Document = {"_id": {"$nin": batches}} if batches else {}
    return [
        (
            ENTRIES_COLLECTION_NAME,
            {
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
            {"_id": {"$nin": values}, "start_intent.bindings.context_outputs": entry_of_them},
        ),
        (
            BATCHES_COLLECTION_NAME,
            {
                **not_own,
                "$or": [
                    {"plan_source.reference": entry_of_them},
                    {"assemblies.part_outputs": entry_of_them},
                ],
            },
        ),
        (
            ITEMS_COLLECTION_NAME,
            {
                **({"batch_id": {"$nin": batches}} if batches else {}),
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

    def _collection(self, name: str) -> DocumentCollection:
        return self._connection.document_collection(name)
