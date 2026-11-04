"""`threads_maintained_rebuilds`: one record per change set and head whose maintained items
module C rebuilds (`MaintainedRebuild`), keyed `<change set>:<head>`. A write is
conditional on the revision it read, so two writers never both win."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ProjectId, ThreadId, TurnId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.refs import GitObjectId
from dmw.threads.domain.maintained_rebuilds import (
    ItemRebuildState,
    MaintainedRebuild,
    RebuildItem,
    RebuildProblem,
    RebuildState,
)

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

MAINTAINED_REBUILDS_COLLECTION_NAME: Final = "threads_maintained_rebuilds"
_OPEN: Final = [RebuildState.RUNNING.value, RebuildState.WAITING_FOR_HOST.value]


class StoredRebuildItem(StoredDocument):
    role: str
    item_id: uuid.UUID
    step: str
    output: str
    state: ItemRebuildState
    turn_id: uuid.UUID | None


class StoredRebuildProblem(StoredDocument):
    code: str
    message: str


class StoredMaintainedRebuild(StoredDocument):
    key: str = Field(alias="_id")
    change_set_id: uuid.UUID
    head: str
    project_id: uuid.UUID
    collection_id: uuid.UUID
    host: uuid.UUID
    attempt: int
    items: list[StoredRebuildItem]
    state: RebuildState
    thread_id: uuid.UUID | None
    problem: StoredRebuildProblem | None
    created_at: datetime
    revision: int

    @classmethod
    def of(cls, record: MaintainedRebuild) -> StoredMaintainedRebuild:
        problem = record.problem
        return cls(
            key=record.key,
            change_set_id=record.change_set_id.value,
            head=str(record.head),
            project_id=record.project_id.value,
            collection_id=record.collection_id.value,
            host=record.host.value,
            attempt=record.attempt,
            items=[
                StoredRebuildItem(
                    role=item.role,
                    item_id=item.item_id.value,
                    step=item.step,
                    output=item.output,
                    state=item.state,
                    turn_id=item.turn_id.value if item.turn_id is not None else None,
                )
                for item in record.items
            ],
            state=record.state,
            thread_id=record.thread_id.value if record.thread_id is not None else None,
            problem=StoredRebuildProblem(code=problem.code, message=problem.message)
            if problem is not None
            else None,
            created_at=record.created_at,
            revision=record.revision,
        )

    def record(self) -> MaintainedRebuild:
        problem = self.problem
        return MaintainedRebuild(
            change_set_id=ChangeSetId(self.change_set_id),
            head=GitObjectId.parse(self.head),
            project_id=ProjectId(self.project_id),
            collection_id=CollectionId(self.collection_id),
            host=UserId(self.host),
            attempt=self.attempt,
            items=tuple(
                RebuildItem(
                    role=item.role,
                    item_id=ItemId(item.item_id),
                    step=item.step,
                    output=item.output,
                    state=item.state,
                    turn_id=TurnId(item.turn_id) if item.turn_id is not None else None,
                )
                for item in self.items
            ),
            state=self.state,
            thread_id=ThreadId(self.thread_id) if self.thread_id is not None else None,
            problem=RebuildProblem(code=problem.code, message=problem.message)
            if problem is not None
            else None,
            created_at=self.created_at,
            revision=self.revision,
        )


@final
class MaintainedRebuildRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            MAINTAINED_REBUILDS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="change_set_created",
                    keys=(
                        ("change_set_id", SortDirection.ASCENDING),
                        ("created_at", SortDirection.DESCENDING),
                    ),
                ),
                IndexDefinition(name="state", keys=(("state", SortDirection.ASCENDING),)),
            ]
        )

    async def find(self, change_set_id: ChangeSetId, head: GitObjectId) -> MaintainedRebuild | None:
        found = await self._collection.find_one({"_id": f"{change_set_id}:{head}"})
        return StoredMaintainedRebuild.from_document(found).record() if found is not None else None

    async def latest_of(self, change_set_id: ChangeSetId) -> MaintainedRebuild | None:
        """The change set's newest record, at any head."""
        found = await self._collection.find_many(
            {"change_set_id": change_set_id.value},
            sort=[("created_at", SortDirection.DESCENDING)],
            limit=1,
        )
        return StoredMaintainedRebuild.from_document(found[0]).record() if found else None

    async def open(self, limit: int) -> list[MaintainedRebuild]:
        """Records that run or wait, oldest first."""
        found = await self._collection.find_many(
            {"state": {"$in": _OPEN}}, sort=[("created_at", SortDirection.ASCENDING)], limit=limit
        )
        return [StoredMaintainedRebuild.from_document(document).record() for document in found]

    async def insert(self, record: MaintainedRebuild) -> MaintainedRebuild:
        """`record`, or the one stored first under its key."""
        if await self._collection.insert_one(StoredMaintainedRebuild.of(record).to_document()) is (
            InsertOutcome.DUPLICATE_KEY
        ):
            found = await self.find(record.change_set_id, record.head)
            if found is not None:
                return found
        return record

    async def replace(self, record: MaintainedRebuild) -> bool:
        """Store `record` over the one it was read as (revision `record.revision - 1`);
        `False` if another write came first."""
        document = StoredMaintainedRebuild.of(record).to_document()
        fields = {name: value for name, value in document.items() if name != "_id"}
        return await self._collection.update_one(
            {"_id": record.key, "revision": record.revision - 1}, {"$set": fields}
        )
