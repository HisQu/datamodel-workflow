"""Registration batches cross boundaries, tolerate repeats and propagate real failures."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.persistence.item_locations_mongo import MongoItemLocations
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ItemId
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.kernel.persistence.documents import Document

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_batched_registration_is_complete_and_idempotent(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        collection = connection.document_collection("content_item_locations")
        locations = MongoItemLocations(collection)
        owner = CollectionId.generate()
        items = [ItemId.generate() for _ in range(2050)]
        await locations.register(owner, items[:1500])
        await locations.register(owner, items)
        await locations.register(owner, [])
        assert await collection.count({}) == len(items)
        for item in (items[0], items[999], items[1000], items[-1]):
            assert await locations.collection_of(item) == owner


async def test_batch_ignores_only_duplicate_keys(tmp_path: Path) -> None:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        collection = connection.document_collection("content_fictional_batches")
        rows: list[Document] = [{"_id": "existing"}, {"_id": "new"}]
        await collection.insert_many(rows[:1])
        await collection.insert_many(rows)
        assert await collection.count({}) == 2
        with pytest.raises(DmwError) as raised:
            await collection.insert_many(
                [{"_id": "existing"}, {"_id": ["invalid-array-id"]}, {"_id": "survives"}]
            )
        assert raised.value.code is ErrorCode.INTERNAL_ERROR
        assert await collection.find_one({"_id": "survives"}) is not None
