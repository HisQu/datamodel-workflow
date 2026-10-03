"""Sync and async adapters share one immutable snapshot byte policy."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from hashlib import sha256

import pytest
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.runtime.snapshot_content_cache import (
    AsyncSnapshotBlobs,
    MONGO_DOCUMENT_BUDGET,
    frozen_blob_document,
)
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from datamodel_workflow.core.errors import InvalidRequest
from tests.support.snapshots import cache, pinned


@pytest.mark.asyncio
async def test_sync_async_adapters_reuse_existing_source_and_generated_units():
    store = cache()
    source = pinned()
    store.put_source(source)
    rows = SimpleNamespace(
        find_one=AsyncMock(side_effect=store.blobs.find_one),
        insert_one=AsyncMock(side_effect=store.blobs.insert_one),
    )
    adapter = AsyncSnapshotBlobs({"dmw_snapshot_blobs": rows})
    assert await adapter.put_blob(source.content) == sha256(source.content).hexdigest()
    rows.insert_one.assert_not_awaited()
    assert len(store.blobs.data) == 1
    sha = await adapter.put_blob(b"generated exact bytes")
    assert store.get_blob(sha) == b"generated exact bytes"
    assert store.put_blob(b"generated exact bytes") == sha
    assert len(store.blobs.data) == 2
    store.blobs.data[f"frozen:{sha}"]["content"] = b"changed"
    with pytest.raises(SnapshotIntegrityError):
        await adapter.get_blob(sha)
    with pytest.raises(SnapshotIntegrityError):
        store.get_blob(sha)


@pytest.mark.asyncio
async def test_concurrent_immutable_insert_verifies_winning_bytes():
    store = cache()
    content = b"shared concurrent unit"

    def racing_insert(document):
        store.blobs.insert_one(document)
        raise DuplicateKeyError("another writer won")

    rows = SimpleNamespace(
        find_one=AsyncMock(side_effect=store.blobs.find_one),
        insert_one=AsyncMock(side_effect=racing_insert),
    )
    adapter = AsyncSnapshotBlobs({"dmw_snapshot_blobs": rows})
    sha = await adapter.put_blob(content)
    assert store.get_blob(sha) == content
    assert len(store.blobs.data) == 1


def test_generated_bytes_use_the_existing_bson_document_budget():
    with pytest.raises(InvalidRequest) as failure:
        frozen_blob_document(b"x" * MONGO_DOCUMENT_BUDGET)
    assert failure.value.code == "snapshot.storage.document_limit"
