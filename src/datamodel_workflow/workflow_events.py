import asyncio
import os
import logging
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import PyMongoError

from MongoDBAPI.database_connector import get_collection


DB_NAME = os.getenv("MONGO_DB", "UserData")
WORKFLOW_EVENTS_COLLECTION = os.getenv("WORKFLOW_EVENTS_COLLECTION", "workflow_events")
WORKFLOW_EVENTS_TTL_SECONDS = int(os.getenv("WORKFLOW_EVENTS_TTL_SECONDS", "604800"))
WORKFLOW_EVENTS_TTL_INDEX = "workflow_events_expires_at_ttl"

logger = logging.getLogger(__name__)


def _now_utc() -> datetime:
    return datetime.utcnow().replace(tzinfo=None)


def _expires_at(now: Optional[datetime] = None) -> datetime:
    base = now or _now_utc()
    return base + timedelta(seconds=WORKFLOW_EVENTS_TTL_SECONDS)


async def _run_with_retry(
    operation_name: str,
    operation,
    *,
    retries: int = 3,
    initial_delay_seconds: float = 0.2,
    raise_on_failure: bool = True,
):
    delay = initial_delay_seconds
    last_error: Optional[Exception] = None

    for attempt in range(1, retries + 1):
        try:
            return await operation()
        except PyMongoError as exc:
            last_error = exc
            if attempt >= retries:
                break
            await asyncio.sleep(delay)
            delay = min(delay * 2.0, 1.5)

    if raise_on_failure and last_error is not None:
        raise last_error

    if last_error is not None:
        logger.warning(
            "Workflow event operation '%s' failed after %s attempts: %s",
            operation_name,
            retries,
            last_error,
        )
    return None


def _normalize_object_id(value: Optional[str]) -> Optional[ObjectId]:
    if not value:
        return None
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def _serialize_event(doc: dict[str, Any]) -> dict[str, Any]:
    serialized = dict(doc)
    serialized["event_id"] = str(serialized.pop("_id"))
    return serialized


async def ensure_workflow_event_indexes() -> None:
    coll = await get_collection(DB_NAME, WORKFLOW_EVENTS_COLLECTION)
    await coll.create_index("owner_user_id")
    await coll.create_index("session_id")
    await coll.create_index("kind")
    await coll.create_index("created_at")

    existing_indexes = await coll.index_information()
    for index_name, index_data in existing_indexes.items():
        if index_data.get("key") == [("expires_at", 1)]:
            existing_ttl = index_data.get("expireAfterSeconds")
            if existing_ttl != 0:
                raise RuntimeError(
                    "Found incompatible TTL index on workflow events 'expires_at': "
                    f"index '{index_name}' has expireAfterSeconds={existing_ttl}, expected 0."
                )
            return

    await coll.create_index(
        [("expires_at", 1)],
        expireAfterSeconds=0,
        name=WORKFLOW_EVENTS_TTL_INDEX,
    )


async def append_workflow_event(
    *,
    session_id: str,
    owner_user_id: str,
    kind: str,
    status: str,
    payload: dict[str, Any],
) -> str:
    coll = await get_collection(DB_NAME, WORKFLOW_EVENTS_COLLECTION)
    now = _now_utc()
    document = {
        "session_id": session_id,
        "owner_user_id": owner_user_id,
        "kind": kind,
        "status": status,
        "payload": payload,
        "created_at": now,
        "updated_at": now,
        "acked_at": None,
        "expires_at": _expires_at(now),
    }

    result = await _run_with_retry(
        "append_workflow_event",
        lambda: coll.insert_one(document),
        retries=5,
        raise_on_failure=True,
    )
    return str(result.inserted_id)


async def list_workflow_events(
    *,
    owner_user_id: str,
    session_id: Optional[str] = None,
    kind: Optional[str] = None,
    after_event_id: Optional[str] = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    coll = await get_collection(DB_NAME, WORKFLOW_EVENTS_COLLECTION)
    safe_limit = max(1, min(limit, 500))
    query: dict[str, Any] = {"owner_user_id": owner_user_id}

    if session_id:
        query["session_id"] = session_id
    if kind:
        query["kind"] = kind

    after_object_id = _normalize_object_id(after_event_id)
    if after_object_id is not None:
        query["_id"] = {"$gt": after_object_id}

    async def _fetch():
        cursor = coll.find(query).sort("_id", 1).limit(safe_limit)
        return await cursor.to_list(length=safe_limit)

    docs = await _run_with_retry(
        "list_workflow_events",
        _fetch,
        retries=3,
        raise_on_failure=True,
    )
    return [_serialize_event(doc) for doc in docs or []]


class AckResult(str, Enum):
    SUCCESS = "success"
    NOT_FOUND = "not_found"
    INVALID_ID = "invalid_id"


async def acknowledge_workflow_event(
    *,
    owner_user_id: str,
    event_id: str,
) -> AckResult:
    """Return one of AckResult.SUCCESS, AckResult.NOT_FOUND, or AckResult.INVALID_ID."""
    object_id = _normalize_object_id(event_id)
    if object_id is None:
        return AckResult.INVALID_ID

    coll = await get_collection(DB_NAME, WORKFLOW_EVENTS_COLLECTION)
    now = _now_utc()

    result = await _run_with_retry(
        "acknowledge_workflow_event",
        lambda: coll.update_one(
            {"_id": object_id, "owner_user_id": owner_user_id},
            {
                "$set": {
                    "acked_at": now,
                    "updated_at": now,
                    "expires_at": _expires_at(now),
                }
            },
        ),
        retries=3,
        raise_on_failure=False,
    )

    if result is None:
        return AckResult.NOT_FOUND
    matched_count = getattr(result, "matched_count", 0)
    return AckResult.SUCCESS if matched_count > 0 else AckResult.NOT_FOUND
