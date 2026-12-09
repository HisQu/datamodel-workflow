"""`threads_imports`: which Threads are imported examples, and of which recording (Thread
import). A Thread without a record here ran live on this server.

The unique index on (project, recording) makes an import idempotent: importing the same
recording into the same project again finds the Thread made the first time.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.domain.recordings import ImportedExample

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId, ThreadId, UserId
    from dmw.kernel.persistence.documents import DocumentCollection, InsertOutcome
    from dmw.kernel.persistence.ports import DatabaseConnection

IMPORTS_COLLECTION_NAME: Final = "threads_imports"


class StoredImport(StoredDocument):
    thread_id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    imported_by: uuid.UUID
    imported_at: datetime
    recording_sha256: str
    recorded_at: datetime
    model: str
    connector_version: str

    def example(self) -> ImportedExample:
        return ImportedExample(
            recorded_at=self.recorded_at,
            model=self.model,
            connector_version=self.connector_version,
            recording_sha256=self.recording_sha256,
        )


def stored_import(
    thread_id: ThreadId,
    *,
    project_id: ProjectId,
    imported_by: UserId,
    imported_at: datetime,
    example: ImportedExample,
) -> StoredImport:
    return StoredImport(
        thread_id=thread_id.value,
        project_id=project_id.value,
        imported_by=imported_by.value,
        imported_at=imported_at,
        recording_sha256=example.recording_sha256,
        recorded_at=example.recorded_at,
        model=example.model,
        connector_version=example.connector_version,
    )


@final
class ImportRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            IMPORTS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="project_recording_unique",
                    keys=(
                        ("project_id", SortDirection.ASCENDING),
                        ("recording_sha256", SortDirection.ASCENDING),
                    ),
                    unique=True,
                )
            ]
        )

    async def insert(self, stored: StoredImport) -> InsertOutcome:
        return await self._collection.insert_one(stored.to_document())

    async def find(self, thread_id: ThreadId) -> ImportedExample | None:
        found = await self._collection.find_one({"_id": thread_id.value})
        return StoredImport.from_document(found).example() if found is not None else None

    async def thread_of(self, project_id: ProjectId, recording_sha256: str) -> uuid.UUID | None:
        """The Thread an earlier import of this recording made in the project."""
        found = await self._collection.find_one(
            {"project_id": project_id.value, "recording_sha256": recording_sha256}
        )
        return StoredImport.from_document(found).thread_id if found is not None else None

    async def imported_thread_ids(self, project_id: ProjectId) -> list[uuid.UUID]:
        """Every Thread an import made in the project: imported recordings, the seeds'
        example Runs among them."""
        found = await self._collection.find_many(
            {"project_id": project_id.value}, sort=[("_id", SortDirection.ASCENDING)], limit=None
        )
        return [StoredImport.from_document(document).thread_id for document in found]
