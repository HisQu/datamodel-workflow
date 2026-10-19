"""In-memory content records, with the same contracts as the MongoDB adapters.

Lets the Git-side tests run without a database. The MongoDB adapters are tested against
the same expectations in `test_content_records_mongo.py`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ChangeSetRecord, CollectionKind, CollectionRecord
    from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId


class InMemoryCollectionRecords:
    def __init__(self) -> None:
        self.records: dict[CollectionId, CollectionRecord] = {}

    async def insert(self, record: CollectionRecord) -> None:
        if record.collection_id in self.records:
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.records[record.collection_id] = record

    async def find(self, collection_id: CollectionId) -> CollectionRecord | None:
        return self.records.get(collection_id)

    async def list_for_project(
        self, project_id: ProjectId, kind: CollectionKind
    ) -> list[CollectionRecord]:
        return sorted(
            (
                record
                for record in self.records.values()
                if record.project_id == project_id and record.kind is kind
            ),
            key=lambda record: record.created_at,
        )


class InMemoryItemLocations:
    def __init__(self) -> None:
        self.locations: dict[ItemId, CollectionId] = {}

    async def register(self, collection_id: CollectionId, item_ids: Sequence[ItemId]) -> None:
        for item_id in item_ids:
            self.locations.setdefault(item_id, collection_id)

    async def collection_of(self, item_id: ItemId) -> CollectionId | None:
        return self.locations.get(item_id)


class InMemoryChangeSetRecords:
    def __init__(self) -> None:
        self.records: dict[ChangeSetId, ChangeSetRecord] = {}

    async def insert(self, record: ChangeSetRecord) -> None:
        if record.change_set_id in self.records:
            raise DmwError(ErrorCode.RESOURCE_ALREADY_EXISTS, "Taken.")
        self.records[record.change_set_id] = record

    async def find(self, change_set_id: ChangeSetId) -> ChangeSetRecord | None:
        return self.records.get(change_set_id)

    async def replace(self, record: ChangeSetRecord) -> None:
        stored = self.records.get(record.change_set_id)
        if stored is None or stored.revision != record.revision - 1:
            raise DmwError(ErrorCode.CONTENT_VERSION_CONFLICT, "Moved.")
        self.records[record.change_set_id] = record


class InMemoryContentRecords:
    def __init__(self) -> None:
        self._collections = InMemoryCollectionRecords()
        self._item_locations = InMemoryItemLocations()
        self._change_sets = InMemoryChangeSetRecords()

    @property
    def collections(self) -> InMemoryCollectionRecords:
        return self._collections

    @property
    def item_locations(self) -> InMemoryItemLocations:
        return self._item_locations

    @property
    def change_sets(self) -> InMemoryChangeSetRecords:
        return self._change_sets

    async def ensure_ready(self) -> None:
        return None
