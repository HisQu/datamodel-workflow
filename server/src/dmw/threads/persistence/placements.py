"""`threads_placements`: the Threads a person settled, snoozed or pinned in their list (F44).

One record per person and Thread once they placed it; a Thread nobody placed has none. A
record that ends active, unpinned and never returned is deleted again. Writes set the whole
placement, so the last of two writes wins, as it would on the screen.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import BaseModel, ConfigDict, Field

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ThreadId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.threads.domain.placements import (
    PLACEMENT_STATE_MACHINE,
    PinOrderEntry,
    PlacementEvent,
    PlacementState,
    ThreadPlacement,
    active_placement,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from dmw.kernel.ids import ProjectId
    from dmw.kernel.persistence.documents import Document, DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

PLACEMENTS_COLLECTION_NAME: Final = "threads_placements"
PIN_ORDERS_COLLECTION_NAME: Final = "threads_pin_orders"


class StoredPlacement(StoredDocument):
    placement_id: uuid.UUID = Field(alias="_id")
    user_id: uuid.UUID
    thread_id: uuid.UUID
    project_id: uuid.UUID
    state: PlacementState
    settled_at: datetime | None
    snoozed_at: datetime | None
    snoozed_until: datetime | None
    woke_at: datetime | None = None
    pinned_at: datetime | None = None
    returned_at: datetime | None = None

    def placement(self) -> ThreadPlacement:
        return ThreadPlacement(
            thread_id=ThreadId(self.thread_id),
            state=self.state,
            pinned_at=self.pinned_at,
            settled_at=self.settled_at,
            snoozed_at=self.snoozed_at,
            snoozed_until=self.snoozed_until,
            woke_at=self.woke_at,
            returned_at=self.returned_at,
        )


@final
class PlacementRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            PLACEMENTS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="person_thread_unique",
                    keys=(
                        ("user_id", SortDirection.ASCENDING),
                        ("thread_id", SortDirection.ASCENDING),
                    ),
                    unique=True,
                ),
                IndexDefinition(
                    name="person_project",
                    keys=(
                        ("user_id", SortDirection.ASCENDING),
                        ("project_id", SortDirection.ASCENDING),
                    ),
                ),
            ]
        )

    async def find(self, user_id: UserId, thread_id: ThreadId) -> ThreadPlacement:
        found = await self._collection.find_one(
            {"user_id": user_id.value, "thread_id": thread_id.value}
        )
        return (
            StoredPlacement.from_document(found).placement()
            if found is not None
            else active_placement(thread_id)
        )

    async def of_project(self, user_id: UserId, project_id: ProjectId) -> list[ThreadPlacement]:
        """The person's placed (pinned, settled or snoozed) Threads in the project."""
        found = await self._collection.find_many(
            {"user_id": user_id.value, "project_id": project_id.value},
            sort=(("thread_id", SortDirection.ASCENDING),),
            limit=None,
        )
        return [StoredPlacement.from_document(document).placement() for document in found]

    async def of_threads(
        self, user_id: UserId, thread_ids: Sequence[ThreadId]
    ) -> list[ThreadPlacement]:
        """The person's placements of these Threads; one they never placed has none."""
        found = await self._collection.find_many(
            {"user_id": user_id.value, "thread_id": {"$in": [tid.value for tid in thread_ids]}},
            sort=(),
            limit=None,
        )
        return [StoredPlacement.from_document(document).placement() for document in found]

    async def save(
        self,
        user_id: UserId,
        project_id: ProjectId,
        placement: ThreadPlacement,
        *,
        replacing: ThreadPlacement,
    ) -> bool:
        """Write `placement` in place of `replacing`, the placement as its writer read it:
        `False`, writing nothing, when another write changed it meanwhile, such as a wake
        (`wake_snoozed`), so no write puts back a state it read before (Sol r5, a lost
        update). Every writer goes through this one rule; it reads again and decides anew."""
        key: Document = {"user_id": user_id.value, "thread_id": placement.thread_id.value}
        as_read = _as_read(key, replacing)
        if placement == active_placement(placement.thread_id):
            if replacing == active_placement(replacing.thread_id):
                return await self._collection.find_one(key) is None
            return await self._collection.delete_one(as_read)
        fields = _fields(project_id, placement)
        if replacing != active_placement(replacing.thread_id):
            return await self._collection.update_one(as_read, {"$set": fields})
        stored = StoredPlacement.model_validate(
            {
                "_id": uuid.uuid4(),
                "user_id": user_id.value,
                "thread_id": placement.thread_id.value,
                **fields,
            }
        )
        # A row written by another request in between: this write read none.
        return await self._collection.insert_one(stored.to_document()) is InsertOutcome.INSERTED

    async def set_aside(self, thread_id: ThreadId, before: datetime) -> list[UserId]:
        """Who has had the Thread snoozed or settled since before `before`."""
        found = await self._collection.find_many(
            {"$or": [_snoozed_before(thread_id, before), _settled_before(thread_id, before)]},
            sort=(),
            limit=None,
            fields=("user_id",),
        )
        return [UserId(_uuid(document["user_id"])) for document in found]

    async def wake_snoozed(
        self, thread_id: ThreadId, at: datetime, *, only: Collection[UserId] | None = None
    ) -> list[UserId]:
        """The snoozes of the Thread begun before `at`, everyone's or `only` these people's,
        turn `woke`. Who woke."""
        woke = PLACEMENT_STATE_MACHINE.apply(PlacementState.SNOOZED, PlacementEvent.THREAD_WOKE)
        return await self._moved(
            _snoozed_before(thread_id, at), only, {"state": woke.value, "woke_at": at}
        )

    async def return_settled(
        self, thread_id: ThreadId, at: datetime, *, only: Collection[UserId]
    ) -> list[UserId]:
        """The Thread asked `only` these people for a person step at `at`: those who settled it
        before then have it back in their active list (`thread_asked`). Who came back."""
        back = PLACEMENT_STATE_MACHINE.apply(PlacementState.SETTLED, PlacementEvent.THREAD_ASKED)
        return await self._moved(
            _settled_before(thread_id, at),
            only,
            {"state": back.value, "settled_at": None, "returned_at": at},
        )

    async def _moved(
        self, matching: Document, only: Collection[UserId] | None, fields: Document
    ) -> list[UserId]:
        """Set `fields` on each placement `matching`, everyone's or `only` these people's,
        each by a conditional update, so a placement written meanwhile stays. Who moved."""
        if only is not None:
            matching = {**matching, "user_id": {"$in": [user_id.value for user_id in only]}}
        found = await self._collection.find_many(matching, sort=(), limit=None, fields=("user_id",))
        moved: list[UserId] = []
        for document in found:
            updated = await self._collection.find_one_and_update(
                {**matching, "_id": document["_id"]}, {"$set": fields}
            )
            if updated is not None:
                moved.append(UserId(StoredPlacement.from_document(updated).user_id))
        return moved


class StoredPinOrderEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    thread_id: uuid.UUID
    pinned_at: datetime


class StoredPinOrder(StoredDocument):
    pin_order_id: uuid.UUID = Field(alias="_id")
    user_id: uuid.UUID
    project_id: uuid.UUID
    entries: list[StoredPinOrderEntry]


@final
class PinOrderRepository:
    """`threads_pin_orders`: each person's order of their pins in a project (F44), one record
    written whole, so of two orders sent at once one wins entirely (Sol, 27 Oct). Kept apart
    from the placements, which never write it: each entry names the pin it orders, so an
    entry for a pin since removed is ignored when read and dropped by the next order."""

    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            PIN_ORDERS_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [
                IndexDefinition(
                    name="person_project_unique",
                    keys=(
                        ("user_id", SortDirection.ASCENDING),
                        ("project_id", SortDirection.ASCENDING),
                    ),
                    unique=True,
                )
            ]
        )

    async def find(self, user_id: UserId, project_id: ProjectId) -> list[PinOrderEntry]:
        found = await self._collection.find_one(
            {"user_id": user_id.value, "project_id": project_id.value}
        )
        if found is None:
            return []
        return [
            PinOrderEntry(thread_id=ThreadId(entry.thread_id), pinned_at=entry.pinned_at)
            for entry in StoredPinOrder.from_document(found).entries
        ]

    async def save(
        self, user_id: UserId, project_id: ProjectId, entries: Sequence[PinOrderEntry]
    ) -> None:
        key: Document = {"user_id": user_id.value, "project_id": project_id.value}
        stored_entries = [
            StoredPinOrderEntry(thread_id=entry.thread_id.value, pinned_at=entry.pinned_at)
            for entry in entries
        ]
        fields = {"entries": [entry.model_dump(mode="python") for entry in stored_entries]}
        if await self._collection.update_one(key, {"$set": fields}):
            return
        stored = StoredPinOrder(
            pin_order_id=uuid.uuid4(),
            user_id=user_id.value,
            project_id=project_id.value,
            entries=stored_entries,
        )
        if await self._collection.insert_one(stored.to_document()) is InsertOutcome.DUPLICATE_KEY:
            # Written by another request in between: this one is the later write.
            await self._collection.update_one(key, {"$set": fields})


def _placement_fields(placement: ThreadPlacement) -> Document:
    """What a stored row holds of a placement. A field an older row lacks reads as `None`, in
    a query too."""
    return {
        "state": placement.state.value,
        "settled_at": placement.settled_at,
        "snoozed_at": placement.snoozed_at,
        "snoozed_until": placement.snoozed_until,
        "woke_at": placement.woke_at,
        "pinned_at": placement.pinned_at,
        "returned_at": placement.returned_at,
    }


def _fields(project_id: ProjectId, placement: ThreadPlacement) -> Document:
    return {"project_id": project_id.value, **_placement_fields(placement)}


def _as_read(key: Document, placement: ThreadPlacement) -> Document:
    """The stored row as `placement` was read. No row stores the active placement, so that
    one is only inserted or found missing against."""
    return {**key, **_placement_fields(placement)}


def _snoozed_before(thread_id: ThreadId, before: datetime) -> Document:
    return {
        "thread_id": thread_id.value,
        "state": PlacementState.SNOOZED.value,
        "snoozed_at": {"$lt": before},
    }


def _settled_before(thread_id: ThreadId, before: datetime) -> Document:
    return {
        "thread_id": thread_id.value,
        "state": PlacementState.SETTLED.value,
        "settled_at": {"$lt": before},
    }


def _uuid(value: object) -> uuid.UUID:
    if not isinstance(value, uuid.UUID):
        raise DmwError(ErrorCode.INTERNAL_ERROR, "A stored placement names no user.")
    return value
