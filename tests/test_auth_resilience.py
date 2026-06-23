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
