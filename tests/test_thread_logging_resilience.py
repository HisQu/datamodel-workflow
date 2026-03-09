import pytest
from pymongo.errors import AutoReconnect

import src.datamodel_workflow.app as app_module
from MongoDBAPI import thread_manager


class _FakeObjectId:
    @staticmethod
    def is_valid(_value: str) -> bool:
        return True

    def __init__(self, value: str):
        self.value = value


class _FakeUpdateResult:
    def __init__(self, modified_count: int):
        self.modified_count = modified_count


@pytest.mark.asyncio
async def test_add_message_returns_none_on_autoreconnect(monkeypatch):
    """Reproduces the MongoDB connection-pool-paused failure path."""

    class _FailingCollection:
        async def update_one(self, *_args, **_kwargs):
            raise AutoReconnect("connection pool paused")

    async def _fake_get_collection(_db, _collection):
        return _FailingCollection()

    monkeypatch.setattr(thread_manager, "get_collection", _fake_get_collection)
    monkeypatch.setattr(thread_manager, "ObjectId", _FakeObjectId)

    result = await thread_manager.add_message(
        mongo_id="fake-thread-id",
        agent="owl_agent",
        message="ttl payload",
    )

    assert result is None


@pytest.mark.asyncio
async def test_add_message_can_return_false_when_update_is_noop(monkeypatch):
    """
    Shows the non-exception path: update_one modified_count==0 returns False.
    This can happen without connectivity errors if no document changes.
    """

    class _NoopCollection:
        async def update_one(self, *_args, **_kwargs):
            return _FakeUpdateResult(modified_count=0)

    async def _fake_get_collection(_db, _collection):
        return _NoopCollection()

    monkeypatch.setattr(thread_manager, "get_collection", _fake_get_collection)
    monkeypatch.setattr(thread_manager, "ObjectId", _FakeObjectId)

    result = await thread_manager.add_message(
        mongo_id="fake-thread-id",
        agent="owl_agent",
        message="ttl payload",
    )

    assert result is False


@pytest.mark.asyncio
async def test_add_message_uses_set_overwrite_semantics(monkeypatch):
    """
    Verifies message writes use $set on a single chat_content.<timestamp> path.
    This means pre-existing keys are overwritten, not inserted as duplicates.
    """
    captured = {}

    class _CapturingCollection:
        async def update_one(self, filter_doc, update_doc):
            captured["filter"] = filter_doc
            captured["update"] = update_doc
            return _FakeUpdateResult(modified_count=1)

    async def _fake_get_collection(_db, _collection):
        return _CapturingCollection()

    monkeypatch.setattr(thread_manager, "get_collection", _fake_get_collection)
    monkeypatch.setattr(thread_manager, "ObjectId", _FakeObjectId)

    result = await thread_manager.add_message(
        mongo_id="fake-thread-id",
        agent="owl_agent",
        message="ttl payload",
    )

    assert result is True
    assert "$set" in captured["update"]
    set_keys = list(captured["update"]["$set"].keys())
    assert len(set_keys) == 1
    assert set_keys[0].startswith("chat_content.")


@pytest.mark.asyncio
async def test_opa_thread_logging_shim_degrades_only_thread_write_error(monkeypatch):
    """Validates our app-level shim behavior for OPA thread logging failures."""

    async def _failing_thread_log(**_kwargs):
        return {
            "status": "error",
            "message": "Error adding message to thread 123.",
        }

    monkeypatch.setattr(
        app_module,
        "_original_opa_add_message_to_thread",
        _failing_thread_log,
    )

    result = await app_module._opa_add_message_to_thread_resilient(
        thread_id="123",
        message="ttl payload",
        user_id="user-1",
        agent="owl_agent",
    )

    assert result["status"] == "ok"
    assert "temporarily unavailable" in result["message"].lower()


@pytest.mark.asyncio
async def test_opa_thread_logging_shim_keeps_real_errors(monkeypatch):
    """Thread ID / validation errors remain fatal and are not swallowed."""

    async def _real_error(**_kwargs):
        return {
            "status": "error",
            "message": "Thread ID is missing.",
        }

    monkeypatch.setattr(
        app_module,
        "_original_opa_add_message_to_thread",
        _real_error,
    )

    result = await app_module._opa_add_message_to_thread_resilient(
        thread_id="",
        message="ttl payload",
        user_id="user-1",
        agent="owl_agent",
    )

    assert result["status"] == "error"
    assert result["message"] == "Thread ID is missing."
