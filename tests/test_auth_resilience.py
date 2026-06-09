from bson import ObjectId
from fastapi import HTTPException
from pymongo.errors import InvalidOperation
from starlette.requests import Request
import pytest

import src.datamodel_workflow.auth as auth_module


def _build_request(accept_language: str = "en") -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"accept-language", accept_language.encode("latin-1"))],
        }
    )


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


class _IndexCollection:
    def __init__(self, index_info):
        self._index_info = dict(index_info)
        self.dropped = []
        self.created = []

    async def index_information(self):
        return dict(self._index_info)

    async def drop_index(self, index_name):
        self.dropped.append(index_name)
        self._index_info.pop(index_name, None)

    async def create_index(self, field, **kwargs):
        self.created.append((field, kwargs))
        index_name = kwargs.get("name", f"{field}_1")
        spec = {"key": [(field, 1)]}
        if "expireAfterSeconds" in kwargs:
            spec["expireAfterSeconds"] = kwargs["expireAfterSeconds"]
        self._index_info[index_name] = spec
        return index_name


@pytest.mark.asyncio
async def test_get_authorized_user_retries_once_on_transient_mongo_failure(monkeypatch):
    user_id = str(ObjectId())
    first_collection = _FailingCollection(
        InvalidOperation("Cannot use AsyncMongoClient after close")
    )
    second_collection = _ReturningCollection(
        {"_id": ObjectId(user_id), "username": "u"}
    )
    collections = [first_collection, second_collection]

    async def _fake_get_collection(_db_name, _collection_name):
        return collections.pop(0)

    monkeypatch.setattr(auth_module, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        auth_module,
        "verify_access_token",
        lambda _token, locale=None: {"sub": user_id},
    )

    user = await auth_module.get_authorized_user(_build_request("en"), "Bearer token")

    assert user["_id"] == ObjectId(user_id)
    assert first_collection.calls == 1
    assert second_collection.calls == 1


@pytest.mark.asyncio
async def test_get_authorized_user_returns_503_after_retry_exhausted(monkeypatch):
    user_id = str(ObjectId())
    failing_collection = _FailingCollection(
        InvalidOperation("Cannot use AsyncMongoClient after close")
    )

    async def _fake_get_collection(_db_name, _collection_name):
        return failing_collection

    monkeypatch.setattr(auth_module, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        auth_module,
        "verify_access_token",
        lambda _token, locale=None: {"sub": user_id},
    )

    with pytest.raises(HTTPException) as exc_info:
        await auth_module.get_authorized_user(_build_request("en"), "Bearer token")

    assert exc_info.value.status_code == 503
    assert "temporarily unavailable" in str(exc_info.value.detail).lower()
    assert failing_collection.calls == 2


@pytest.mark.asyncio
async def test_ensure_expires_ttl_index_recreates_legacy_non_ttl_index():
    collection = _IndexCollection(
        {
            "expires_at_1": {"key": [("expires_at", 1)]},
        }
    )

    await auth_module._ensure_expires_ttl_index(collection, "refresh_tokens")

    assert "expires_at_1" in collection.dropped
    assert collection.created == [
        ("expires_at", {"expireAfterSeconds": 0, "name": "expires_at_1"})
    ]


@pytest.mark.asyncio
async def test_ensure_expires_ttl_index_keeps_existing_ttl_index():
    collection = _IndexCollection(
        {
            "expires_at_1": {
                "key": [("expires_at", 1)],
                "expireAfterSeconds": 0,
            }
        }
    )

    await auth_module._ensure_expires_ttl_index(collection, "verification_tokens")

    assert collection.dropped == []
    assert collection.created == []
