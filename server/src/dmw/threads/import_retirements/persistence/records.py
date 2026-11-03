"""The stored records of imported example Runs, for `import_retirements/service.py`, which
retires the Runs a seed no longer ships. Only it uses this.

A Run is found by its import record (`threads_imports`): the recording's provenance, stored
exactly as the saved-run file gave it, in one project. What module C holds that a person or an
agent added on top of a Run is read here too (`StoredAdditions`). The records that belong only
to the Run are its Thread record, first, so no read finds a Run whose log is going; then its
entries, turns, kept HTML pages and people's placements of it; and, last, its import record, so
a removal cut short is found again by that record and finished. A pin order's entry for a
removed pin is ignored when read and dropped by the next order (`PinOrderRepository`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import ThreadId
from dmw.kernel.persistence.documents import SortDirection
from dmw.threads.batches.persistence.batches import BATCHES_COLLECTION_NAME
from dmw.threads.batches.persistence.items import ITEMS_COLLECTION_NAME
from dmw.threads.domain.entries import HostingChange
from dmw.threads.memories.persistence.memories import MEMORIES_COLLECTION_NAME
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.persistence.html_pages import HTML_PAGES_COLLECTION_NAME
from dmw.threads.persistence.imports import IMPORTS_COLLECTION_NAME, StoredImport
from dmw.threads.persistence.last_hosts import LAST_HOSTS_COLLECTION_NAME, LAST_PCS_COLLECTION_NAME
from dmw.threads.persistence.placements import PLACEMENTS_COLLECTION_NAME
from dmw.threads.persistence.sessions_offers import OFFERS_COLLECTION_NAME, SESSIONS_COLLECTION_NAME
from dmw.threads.persistence.threads import THREADS_COLLECTION_NAME
from dmw.threads.persistence.turns import TURNS_COLLECTION_NAME

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.services.thread_actions.imports import RecordingProvenance

IMPORTED_ENTRY_KEY: Final = re.compile(r"^import:\d+$")
"""The idempotency key the import gives each entry it writes (`imports.py`, `_draft`)."""
_A_CLOSE: Final = {"kind": "hosting_changed", "payload.change": HostingChange.CLOSED.value}
"""A close adds nothing to a Run; the retirement closes one itself before it removes it."""
_LIVE_RECORDS: Final = (
    LAST_HOSTS_COLLECTION_NAME,
    LAST_PCS_COLLECTION_NAME,
    SESSIONS_COLLECTION_NAME,
    OFFERS_COLLECTION_NAME,
)
"""Records a Thread gets only once someone hosts it live."""
_OWN_RECORDS: Final = (
    ENTRIES_COLLECTION_NAME,
    TURNS_COLLECTION_NAME,
    HTML_PAGES_COLLECTION_NAME,
    PLACEMENTS_COLLECTION_NAME,
)
"""Records that belong only to one Thread, by its `thread_id`."""


@dataclass(frozen=True, slots=True, kw_only=True)
class StoredAdditions:
    """What module C holds that people or agents added on top of one imported Run."""

    forks: int
    """Threads forked from it: a fork reads its parent's entries."""
    added_entries: int
    """Entries in it the import did not write, but a close: a note, a message, an answer, a
    later step."""
    memories: int
    """Memories kept in it or quoting it."""
    pins: int
    """People's pins of it."""
    references: int
    """Other Threads' entries, batches and live records that name it or its entries."""


@final
class ImportedRunRecords:
    __slots__ = ("_connection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._connection = connection

    async def imported_from(
        self, project_id: ProjectId, recordings: Sequence[RecordingProvenance]
    ) -> list[ThreadId]:
        """The project's Threads imported from these recordings: each import record whose
        provenance equals one of them in all three fields."""
        if not recordings:
            return []
        found = await self._collection(IMPORTS_COLLECTION_NAME).find_many(
            {
                "project_id": project_id.value,
                "$or": [
                    {
                        "recorded_at": recording.recorded_at,
                        "model": recording.model,
                        "connector_version": recording.connector_version,
                    }
                    for recording in recordings
                ],
            },
            sort=(("_id", SortDirection.ASCENDING),),
            limit=None,
        )
        return [ThreadId(StoredImport.from_document(record).thread_id) for record in found]

    async def entry_numbers(self, thread_id: ThreadId) -> list[int]:
        """The numbers of the Run's own entries."""
        found = await self._collection(ENTRIES_COLLECTION_NAME).find_many(
            {"thread_id": thread_id.value},
            sort=(("number", SortDirection.ASCENDING),),
            limit=None,
            fields=("number",),
        )
        return [number for entry in found if isinstance(number := entry.get("number"), int)]

    async def added_on_top(self, thread_id: ThreadId) -> StoredAdditions:
        value, text = thread_id.value, str(thread_id)
        entry_of_it = re.compile(f"^{re.escape(text)}#")
        live: Document = {"thread_id": value}
        named_elsewhere: list[tuple[str, Document]] = [
            (
                ENTRIES_COLLECTION_NAME,
                {
                    "thread_id": {"$ne": value},
                    "$or": [
                        {"payload.mentions.entry": entry_of_it},
                        {"payload.bindings.context_outputs": entry_of_it},
                        {"payload.correction_base.result_ref": entry_of_it},
                        {"payload.concerns.thread_id": text},
                    ],
                },
            ),
            (
                THREADS_COLLECTION_NAME,
                {"_id": {"$ne": value}, "start_intent.bindings.context_outputs": entry_of_it},
            ),
            (
                BATCHES_COLLECTION_NAME,
                {
                    "$or": [
                        {"plan_source.reference": entry_of_it},
                        {"assemblies.part_outputs": entry_of_it},
                    ]
                },
            ),
            (
                ITEMS_COLLECTION_NAME,
                {"$or": [{"thread_id": value}, {"earlier_attempts.thread_id": value}]},
            ),
            *((name, live) for name in _LIVE_RECORDS),
        ]
        return StoredAdditions(
            forks=await self._count(THREADS_COLLECTION_NAME, {"parent_thread_id": value}),
            added_entries=await self._count(
                ENTRIES_COLLECTION_NAME,
                {
                    "thread_id": value,
                    "idempotency_key": {"$not": IMPORTED_ENTRY_KEY},
                    "$nor": [_A_CLOSE],
                },
            ),
            memories=await self._count(
                MEMORIES_COLLECTION_NAME,
                {"$or": [{"attached_to.thread_id": value}, {"sources.entry": entry_of_it}]},
            ),
            pins=await self._count(
                PLACEMENTS_COLLECTION_NAME, {"thread_id": value, "pinned_at": {"$ne": None}}
            ),
            references=sum([await self._count(name, query) for name, query in named_elsewhere]),
        )

    async def remove(self, thread_id: ThreadId) -> None:
        """Every record that belongs only to the Run: its Thread record first, its import
        record last. Removing what is already gone is no error."""
        value = thread_id.value
        await self._collection(THREADS_COLLECTION_NAME).delete_many({"_id": value})
        for name in _OWN_RECORDS:
            await self._collection(name).delete_many({"thread_id": value})
        await self._collection(IMPORTS_COLLECTION_NAME).delete_many({"_id": value})

    def _collection(self, name: str) -> DocumentCollection:
        return self._connection.document_collection(name)

    async def _count(self, name: str, query: Document) -> int:
        return await self._collection(name).count(query)
