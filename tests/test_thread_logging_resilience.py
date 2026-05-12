import logging
import pytest
from pymongo.errors import AutoReconnect

import src.datamodel_workflow.thread_logging_resilience as resilience_module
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
async def test_opa_thread_logging_shim_degrades_only_thread_write_error():
    """Validates our app-level shim behavior for OPA thread logging failures."""
    attempts = {"count": 0}

    async def _failing_thread_log(**_kwargs):
        attempts["count"] += 1
        return {
            "status": "error",
            "message": "Error adding message to thread 123: connection pool paused.",
        }

    async def _no_sleep(_seconds: float):
        return None

    result = await resilience_module.resilient_add_message_to_thread(
        original_add_message=_failing_thread_log,
        thread_id="123",
        message="ttl payload",
        user_id="user-1",
        agent="owl_agent",
        transient_errors=(AutoReconnect,),
        logger=logging.getLogger(__name__),
        sleep=_no_sleep,
    )

    assert attempts["count"] == 3
    assert result["status"] == "ok"
    assert "temporarily unavailable" in result["message"].lower()


@pytest.mark.asyncio
async def test_opa_thread_logging_shim_recovers_when_retry_succeeds():
    """If a transient write error clears, wrapper should return success from retry."""
    attempts = {"count": 0}

    async def _flaky_thread_log(**_kwargs):
        attempts["count"] += 1
        if attempts["count"] == 1:
            return {
                "status": "error",
                "message": "Error adding message to thread 123: connection pool paused.",
            }
        return {"status": "ok"}

    async def _no_sleep(_seconds: float):
        return None

    result = await resilience_module.resilient_add_message_to_thread(
        original_add_message=_flaky_thread_log,
        thread_id="123",
        message="ttl payload",
        user_id="user-1",
        agent="owl_agent",
        transient_errors=(AutoReconnect,),
        logger=logging.getLogger(__name__),
        sleep=_no_sleep,
    )

    assert attempts["count"] == 2
    assert result["status"] == "ok"


@pytest.mark.asyncio
async def test_opa_thread_logging_shim_keeps_real_errors():
    """Thread ID / validation errors remain fatal and are not swallowed."""

    async def _real_error(**_kwargs):
        return {
            "status": "error",
            "message": "Thread ID is missing.",
        }

    result = await resilience_module.resilient_add_message_to_thread(
        original_add_message=_real_error,
        thread_id="",
        message="ttl payload",
        user_id="user-1",
        agent="owl_agent",
        transient_errors=(AutoReconnect,),
        logger=logging.getLogger(__name__),
    )

    assert result["status"] == "error"
    assert result["message"] == "Thread ID is missing."


@pytest.mark.asyncio
async def test_opa_thread_logging_shim_does_not_degrade_non_transient_thread_error():
    async def _thread_log_non_transient_error(**_kwargs):
        return {
            "status": "error",
            "message": "Error adding message to thread 123: validation failed.",
        }

    result = await resilience_module.resilient_add_message_to_thread(
        original_add_message=_thread_log_non_transient_error,
        thread_id="123",
        message="ttl payload",
        user_id="user-1",
        agent="owl_agent",
        transient_errors=(AutoReconnect,),
        logger=logging.getLogger(__name__),
    )

    assert result["status"] == "error"
    assert "validation failed" in result["message"]


@pytest.mark.asyncio
async def test_opa_thread_logging_shim_degrades_transient_exceptions():
    attempts = {"count": 0}

    async def _raising_thread_log(**_kwargs):
        attempts["count"] += 1
        raise AutoReconnect("connection pool paused")

    async def _no_sleep(_seconds: float):
        return None

    result = await resilience_module.resilient_add_message_to_thread(
        original_add_message=_raising_thread_log,
        thread_id="123",
        message="ttl payload",
        user_id="user-1",
        agent="owl_agent",
        transient_errors=(AutoReconnect,),
        logger=logging.getLogger(__name__),
        sleep=_no_sleep,
    )

    assert attempts["count"] == 3
    assert result["status"] == "ok"


@pytest.mark.asyncio
async def test_opa_thread_logging_shim_reraises_non_mongo_exceptions():
    async def _raising_thread_log(**_kwargs):
        raise ValueError("unexpected bug")

    with pytest.raises(ValueError, match="unexpected bug"):
        await resilience_module.resilient_add_message_to_thread(
            original_add_message=_raising_thread_log,
            thread_id="123",
            message="ttl payload",
            user_id="user-1",
            agent="owl_agent",
            transient_errors=(AutoReconnect,),
            logger=logging.getLogger(__name__),
        )
