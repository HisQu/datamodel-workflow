from bson import ObjectId
from fastapi import HTTPException
from pymongo.errors import InvalidOperation
import pytest

import src.datamodel_workflow.auth as auth_module


class _FailingCollection:
    def __init__(self, exc: Exception):
        self.exc = exc
        self.calls = 0

    async def find_one(self, _query):
        self.calls += 1
        raise self.exc


class _ReturningCollection:
    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    async def find_one(self, _query):
        self.calls += 1
        return self.payload


@pytest.mark.asyncio
async def test_get_current_user_retries_once_on_transient_mongo_failure(monkeypatch):
    user_id = str(ObjectId())
    first_collection = _FailingCollection(InvalidOperation("Cannot use AsyncMongoClient after close"))
    second_collection = _ReturningCollection({"_id": ObjectId(user_id), "username": "u"})
    collections = [first_collection, second_collection]

    async def _fake_get_collection(_db_name, _collection_name):
        return collections.pop(0)

    monkeypatch.setattr(auth_module, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        auth_module,
        "verify_access_token",
        lambda _token: {"sub": user_id},
    )

    user = await auth_module.get_current_user("Bearer token")

    assert user["_id"] == ObjectId(user_id)
    assert first_collection.calls == 1
    assert second_collection.calls == 1


@pytest.mark.asyncio
async def test_get_current_user_returns_503_after_retry_exhausted(monkeypatch):
    user_id = str(ObjectId())
    failing_collection = _FailingCollection(InvalidOperation("Cannot use AsyncMongoClient after close"))

    async def _fake_get_collection(_db_name, _collection_name):
        return failing_collection

    monkeypatch.setattr(auth_module, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        auth_module,
        "verify_access_token",
        lambda _token: {"sub": user_id},
    )

    with pytest.raises(HTTPException) as exc_info:
        await auth_module.get_current_user("Bearer token")

    assert exc_info.value.status_code == 503
    assert "temporarily unavailable" in str(exc_info.value.detail).lower()
    assert failing_collection.calls == 2
