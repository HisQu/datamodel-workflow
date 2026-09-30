from starlette.requests import Request
from types import SimpleNamespace
from unittest.mock import AsyncMock
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError, OperationFailure, ServerSelectionTimeoutError
import pytest

import datamodel_workflow.auth as auth_module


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


@pytest.mark.asyncio
@pytest.mark.parametrize("error,status", [
    (RuntimeError("private duplicate key wording"), 500),
    (DuplicateKeyError("private duplicate credentials"), 409),
])
async def test_registration_duplicate_classification_is_typed_and_safe(monkeypatch, caplog, error, status):
    collection = SimpleNamespace(insert_one=AsyncMock(side_effect=error))
    monkeypatch.setattr(auth_module, "get_collection", AsyncMock(return_value=collection))
    monkeypatch.setattr(auth_module, "ph", SimpleNamespace(hash=lambda _password: "test hash"))
    with pytest.raises(HTTPException) as failure:
        await auth_module.register(auth_module.RegisterIn(
            username="tester", email="tester@example.org", password="testpassword"), _build_request())
    assert failure.value.status_code == status
    assert "private" not in str(failure.value.detail) + caplog.text
    if status == 500:
        assert failure.value.detail["code"] == "internal_error"
        assert failure.value.detail["error_id"] in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("error,status,calls", [
    (RuntimeError("private driver URL"), 500, 1),
    (ServerSelectionTimeoutError("private driver URL"), 503, 2),
])
async def test_authentication_db_faults_keep_retry_and_safe_diagnostics(monkeypatch, caplog, error, status, calls):
    collection = SimpleNamespace(find_one=AsyncMock(side_effect=error))
    monkeypatch.setattr(auth_module, "get_collection", AsyncMock(return_value=collection))
    monkeypatch.setattr(auth_module, "verify_access_token", lambda *_args, **_kwargs: {"sub": "a" * 24})
    with pytest.raises(HTTPException) as failure:
        await auth_module.get_current_user(_build_request(), Authorization="Bearer valid")
    assert failure.value.status_code == status
    assert collection.find_one.await_count == calls
    assert "private driver URL" not in str(failure.value.detail) + caplog.text
    if status == 500:
        assert failure.value.detail["code"] == "internal_error"


@pytest.mark.asyncio
async def test_index_missing_uses_driver_code_not_exception_text():
    missing = SimpleNamespace(drop_index=AsyncMock(side_effect=OperationFailure("private", code=27)))
    await auth_module._drop_index_if_exists(missing, "expires_at_1")
    faulty = SimpleNamespace(drop_index=AsyncMock(side_effect=RuntimeError("index not found private")))
    with pytest.raises(RuntimeError):
        await auth_module._drop_index_if_exists(faulty, "expires_at_1")
