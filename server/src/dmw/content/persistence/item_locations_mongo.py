"""Idempotent item locations, registered in bounded database batches."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Final, final

from pydantic import Field

from dmw.kernel.ids import CollectionId
from dmw.kernel.persistence.stored_documents import StoredDocument

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ItemId
    from dmw.kernel.persistence.documents import DocumentCollection

ITEM_LOCATION_BATCH_SIZE: Final = 1000


class _ItemLocationDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    collection_id: uuid.UUID


@final
class MongoItemLocations:
    __slots__ = ("_collection",)

    def __init__(self, collection: DocumentCollection) -> None:
        self._collection = collection

    async def register(self, collection_id: CollectionId, item_ids: Sequence[ItemId]) -> None:
        for start in range(0, len(item_ids), ITEM_LOCATION_BATCH_SIZE):
            await self._collection.insert_many(
                [
                    _ItemLocationDocument(
                        id=item_id.value, collection_id=collection_id.value
                    ).to_document()
                    for item_id in item_ids[start : start + ITEM_LOCATION_BATCH_SIZE]
                ]
            )

    async def collection_of(self, item_id: ItemId) -> CollectionId | None:
        document = await self._collection.find_one({"_id": item_id.value})
        if document is None:
            return None
        return CollectionId(_ItemLocationDocument.from_document(document).collection_id)

    async def lives_in(self, item_id: ItemId, collection_ids: Sequence[CollectionId]) -> bool:
        scoped = {"_id": item_id.value, "collection_id": {"$in": [c.value for c in collection_ids]}}
        return await self._collection.find_one(scoped) is not None
