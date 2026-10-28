"""`threads_presentations_due`: the accepted results whose documents' presentation runs are
still due (F84 D-07; BA15C-02). The outbox of an acceptance's renders, as module B's change-set
outbox holds a review's outcomes.

`ResultAcceptances` writes one when a curator accepts instance data, right after module D
records the decision and before the answer is appended, so no stop between the two loses it.
`DocumentPresentations` delivers it (the appended answer is the fast path; startup and every
maintenance round deliver what is left) and deletes it once a run of each document the result
names exists. Runs are keyed by result and document, so delivering again starts nothing twice.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.ids import UserId
from dmw.kernel.persistence.documents import IndexDefinition, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import DocumentCollection
    from dmw.kernel.persistence.ports import DatabaseConnection

PRESENTATIONS_DUE_COLLECTION_NAME: Final = "threads_presentations_due"


@dataclass(frozen=True, slots=True)
class PresentationDue:
    """An accepted result whose documents' runs are due, by the curator who accepted it."""

    result: str
    """The result key."""
    curator: UserId
    """Who accepted it: the runs are theirs."""
    due_at: datetime


class StoredPresentationDue(StoredDocument):
    result: str = Field(alias="_id")
    curator: uuid.UUID
    due_at: datetime


@final
class PresentationDueRepository:
    __slots__ = ("_collection",)

    def __init__(self, connection: DatabaseConnection) -> None:
        self._collection: DocumentCollection = connection.document_collection(
            PRESENTATIONS_DUE_COLLECTION_NAME
        )

    async def ensure_indexes(self) -> None:
        await self._collection.ensure_indexes(
            [IndexDefinition(name="oldest", keys=(("due_at", SortDirection.ASCENDING),))]
        )

    async def note(self, due: PresentationDue) -> None:
        """Due once; noting the same result again keeps the first record."""
        await self._collection.insert_one(
            StoredPresentationDue(
                result=due.result, curator=due.curator.value, due_at=due.due_at
            ).to_document()
        )

    async def page(self, after: PresentationDue | None, limit: int) -> list[PresentationDue]:
        """Oldest first, the records after `after`: a record that stays due does not hold up
        the ones behind it."""
        query: dict[str, object] = (
            {}
            if after is None
            else {
                "$or": [
                    {"due_at": {"$gt": after.due_at}},
                    {"due_at": after.due_at, "_id": {"$gt": after.result}},
                ]
            }
        )
        found = await self._collection.find_many(
            query,
            sort=(("due_at", SortDirection.ASCENDING), ("_id", SortDirection.ASCENDING)),
            limit=limit,
        )
        return [_due(StoredPresentationDue.from_document(document)) for document in found]

    async def find(self, result: str) -> PresentationDue | None:
        found = await self._collection.find_one({"_id": result})
        return None if found is None else _due(StoredPresentationDue.from_document(found))

    async def delivered(self, result: str) -> None:
        await self._collection.delete_one({"_id": result})


def _due(stored: StoredPresentationDue) -> PresentationDue:
    return PresentationDue(
        result=stored.result, curator=UserId(stored.curator), due_at=stored.due_at
    )
