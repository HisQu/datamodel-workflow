"""Datasets, dataset versions and exports over the document-collection port
(`data_datasets`, `data_dataset_versions`, `data_exports`).

A version's insert is the commit point: its `_id` is `<dataset id>/<number>`, so of two
writers of the same number one inserts and the other learns of the conflict. The
dataset's `latest_version` is a projection written afterwards and only ever moves forward.
Versions are never updated (invariant 4). An export moves only along its state machine,
by a write that names the state it moves from.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field, JsonValue

from dmw.data.knowledge.domain.datasets import DatasetMetadata, DatasetRecord, DatasetVersion
from dmw.data.knowledge.domain.exports import EXPORT_STATE_MACHINE, ExportRecord, ExportState
from dmw.data.knowledge.persistence.stored_values import stored_value
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.exports import ExportEvent
    from dmw.data.knowledge.domain.values import DatasetId, ExportId
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.documents import Document, DocumentCollection

DATASETS_COLLECTION_NAME: Final = "data_datasets"
DATASET_VERSIONS_COLLECTION_NAME: Final = "data_dataset_versions"
EXPORTS_COLLECTION_NAME: Final = "data_exports"


class _DatasetDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    project_id: uuid.UUID
    updated_at: datetime
    latest_version: int
    dataset: dict[str, JsonValue]


class _VersionDocument(StoredDocument):
    id: str = Field(alias="_id")
    dataset_id: uuid.UUID
    number: int
    version: dict[str, JsonValue]


class _ExportDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    dataset_id: uuid.UUID
    version: int
    state: ExportState
    export: dict[str, JsonValue]


@final
class MongoDatasetRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="project_updated",
            keys=(
                ("project_id", SortDirection.ASCENDING),
                ("updated_at", SortDirection.DESCENDING),
            ),
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def ensure_ready(self) -> None:
        await self._collection.ensure_indexes(self.INDEXES)

    async def insert(self, record: DatasetRecord) -> None:
        outcome = await self._collection.insert_one(_dataset_document(record).to_document())
        if outcome is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "A dataset with this ID already exists.",
                details={"resource_kind": "dataset"},
            )

    async def find(self, dataset_id: DatasetId) -> DatasetRecord | None:
        document = await self._collection.find_one({"_id": dataset_id.value})
        return _dataset(document) if document is not None else None

    async def list_of_project(self, project_id: ProjectId) -> list[DatasetRecord]:
        documents = await self._collection.find_many(
            {"project_id": project_id.value},
            sort=[("updated_at", SortDirection.DESCENDING), ("_id", SortDirection.ASCENDING)],
            limit=None,
        )
        return [_dataset(document) for document in documents]

    async def update_metadata(
        self, dataset_id: DatasetId, metadata: DatasetMetadata, at: datetime
    ) -> DatasetRecord | None:
        updated = await self._collection.find_one_and_update(
            {"_id": dataset_id.value},
            {
                "$set": {
                    "dataset.metadata": metadata.model_dump(mode="json"),
                    "dataset.updated_at": at.isoformat(),
                    "updated_at": at,
                }
            },
        )
        return _dataset(updated) if updated is not None else None

    async def note_version(self, dataset_id: DatasetId, number: int, at: datetime) -> None:
        """Move the projection forward to `number`; never back."""
        await self._collection.update_one(
            {"_id": dataset_id.value, "latest_version": {"$lt": number}},
            {
                "$set": {
                    "latest_version": number,
                    "dataset.latest_version": number,
                    "dataset.updated_at": at.isoformat(),
                    "updated_at": at,
                }
            },
        )


@final
class MongoDatasetVersionRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="dataset_number",
            keys=(("dataset_id", SortDirection.ASCENDING), ("number", SortDirection.DESCENDING)),
            unique=True,
        ),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def ensure_ready(self) -> None:
        await self._collection.ensure_indexes(self.INDEXES)

    async def insert(self, version: DatasetVersion) -> bool:
        """True if written; False if the dataset already has a version with this number."""
        stored = _VersionDocument(
            id=f"{version.release.dataset_id}/{version.release.number}",
            dataset_id=uuid.UUID(version.release.dataset_id),
            number=version.release.number,
            version=version.model_dump(mode="json"),
        )
        return await self._collection.insert_one(stored.to_document()) is InsertOutcome.INSERTED

    async def find(self, dataset_id: DatasetId, number: int) -> DatasetVersion | None:
        document = await self._collection.find_one({"_id": f"{dataset_id}/{number}"})
        return _version(document) if document is not None else None

    async def latest_number(self, dataset_id: DatasetId) -> int:
        documents = await self._collection.find_many(
            {"dataset_id": dataset_id.value}, sort=[("number", SortDirection.DESCENDING)], limit=1
        )
        return _VersionDocument.from_document(documents[0]).number if documents else 0

    async def list_of(self, dataset_id: DatasetId) -> list[DatasetVersion]:
        documents = await self._collection.find_many(
            {"dataset_id": dataset_id.value},
            sort=[("number", SortDirection.DESCENDING)],
            limit=None,
        )
        return [_version(document) for document in documents]


@final
class MongoExportRecords:
    __slots__ = ("_collection",)

    INDEXES: Final = (
        IndexDefinition(
            name="dataset_version",
            keys=(("dataset_id", SortDirection.ASCENDING), ("version", SortDirection.ASCENDING)),
        ),
        IndexDefinition(name="state", keys=(("state", SortDirection.ASCENDING),)),
    )

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def ensure_ready(self) -> None:
        await self._collection.ensure_indexes(self.INDEXES)

    async def insert(self, record: ExportRecord) -> None:
        outcome = await self._collection.insert_one(_export_document(record).to_document())
        if outcome is InsertOutcome.DUPLICATE_KEY:
            raise DmwError(
                ErrorCode.RESOURCE_ALREADY_EXISTS,
                "An export with this ID already exists.",
                details={"resource_kind": "export"},
            )

    async def find(self, export_id: ExportId) -> ExportRecord | None:
        document = await self._collection.find_one({"_id": export_id.value})
        return _export(document) if document is not None else None

    async def list_of(self, dataset_id: DatasetId, number: int) -> list[ExportRecord]:
        documents = await self._collection.find_many(
            {"dataset_id": dataset_id.value, "version": number},
            sort=[("_id", SortDirection.DESCENDING)],
            limit=None,
        )
        return [_export(document) for document in documents]

    async def succeeded_of_dataset(self, dataset_id: DatasetId) -> list[ExportRecord]:
        """The dataset's successful exports to any target, newest first."""
        documents = await self._collection.find_many(
            {"dataset_id": dataset_id.value, "state": ExportState.SUCCEEDED.value},
            sort=[("_id", SortDirection.DESCENDING)],
            limit=None,
        )
        return [_export(document) for document in documents]

    async def list_in_state(self, state: ExportState) -> list[ExportRecord]:
        documents = await self._collection.find_many(
            {"state": state.value}, sort=[("_id", SortDirection.ASCENDING)], limit=None
        )
        return [_export(document) for document in documents]

    async def transition(
        self, record: ExportRecord, event: ExportEvent, changed: ExportRecord
    ) -> ExportRecord:
        """Write `changed`, whose state must be where `event` leads from the record's
        state; only if the stored state is still the record's."""
        target = EXPORT_STATE_MACHINE.apply(record.state, event)
        if changed.state is not target:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "An export change names another state than its event leads to.",
                details={"state_machine": "dataset_export", "event": event.value},
            )
        updated = await self._collection.find_one_and_update(
            {"_id": uuid.UUID(record.export_id), "state": record.state.value},
            {"$set": {"state": target.value, "export": changed.model_dump(mode="json")}},
        )
        if updated is None:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "The export moved on meanwhile; read it again.",
                details={"state_machine": "dataset_export", "state": record.state.value},
            )
        return _export(updated)


def _dataset_document(record: DatasetRecord) -> _DatasetDocument:
    return _DatasetDocument(
        id=uuid.UUID(record.dataset_id),
        project_id=uuid.UUID(record.project_id),
        updated_at=record.updated_at,
        latest_version=record.latest_version,
        dataset=record.model_dump(mode="json"),
    )


def _dataset(document: Document) -> DatasetRecord:
    return stored_value(DatasetRecord, _DatasetDocument.from_document(document).dataset)


def _version(document: Document) -> DatasetVersion:
    return stored_value(DatasetVersion, _VersionDocument.from_document(document).version)


def _export_document(record: ExportRecord) -> _ExportDocument:
    return _ExportDocument(
        id=uuid.UUID(record.export_id),
        dataset_id=uuid.UUID(record.dataset_id),
        version=record.version,
        state=record.state,
        export=record.model_dump(mode="json"),
    )


def _export(document: Document) -> ExportRecord:
    return stored_value(ExportRecord, _ExportDocument.from_document(document).export)
