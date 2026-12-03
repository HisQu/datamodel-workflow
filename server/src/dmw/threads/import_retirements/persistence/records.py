"""The stored records of imported example Runs, for `import_retirements/service.py`, which
retires the Runs a seed no longer ships. Only it uses this.

A Run is found by its import record (`threads_imports`): the recording's provenance, stored
exactly as the saved-run file gave it, in one project. What module C holds that keeps an imported
Run from its retirement alone is read here too (`StoredAdditions`). What people built on a Run
from outside it, and removing a Run's own records, are `run_removal/persistence/records.py`'s.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import ThreadId
from dmw.kernel.persistence.documents import SortDirection
from dmw.threads.domain.entries import HostingChange
from dmw.threads.persistence.entries import ENTRIES_COLLECTION_NAME
from dmw.threads.persistence.imports import IMPORTS_COLLECTION_NAME, StoredImport
from dmw.threads.persistence.placements import PLACEMENTS_COLLECTION_NAME
from dmw.threads.run_removal.persistence.records import LIVE_RECORDS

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


@dataclass(frozen=True, slots=True, kw_only=True)
class StoredAdditions:
    """What module C holds on one imported Run that the retirement keeps it for, beyond what
    people built on it from outside (`RunRecords.built_on`)."""

    added_entries: int
    """Entries in it the import did not write, but a close: a note, a message, an answer, a
    later step."""
    pins: int
    """People's pins of it."""
    live_records: int
    """Its live hosting records: someone hosted it live."""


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

    async def added_on_top(self, thread_id: ThreadId) -> StoredAdditions:
        value = thread_id.value
        return StoredAdditions(
            added_entries=await self._count(
                ENTRIES_COLLECTION_NAME,
                {
                    "thread_id": value,
                    "idempotency_key": {"$not": IMPORTED_ENTRY_KEY},
                    "$nor": [_A_CLOSE],
                },
            ),
            pins=await self._count(
                PLACEMENTS_COLLECTION_NAME, {"thread_id": value, "pinned_at": {"$ne": None}}
            ),
            live_records=sum(
                [await self._count(name, {"thread_id": value}) for name in LIVE_RECORDS]
            ),
        )

    def _collection(self, name: str) -> DocumentCollection:
        return self._connection.document_collection(name)

    async def _count(self, name: str, query: Document) -> int:
        return await self._collection(name).count(query)
