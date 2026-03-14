import os
import logging
from typing import Any, Optional

from bson import ObjectId
from bson.errors import InvalidId

from MongoDBAPI.database_connector import get_collection
from .mongo_resilience import expires_at, now_utc, run_with_retry


DB_NAME = os.getenv("MONGO_DB", "UserData")
WORKFLOW_EVENTS_COLLECTION = os.getenv("WORKFLOW_EVENTS_COLLECTION", "workflow_events")
WORKFLOW_EVENTS_TTL_SECONDS = int(os.getenv("WORKFLOW_EVENTS_TTL_SECONDS", "604800"))
WORKFLOW_EVENTS_TTL_INDEX = "workflow_events_expires_at_ttl"

logger = logging.getLogger(__name__)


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
    now = now_utc()
    document = {
        "session_id": session_id,
        "owner_user_id": owner_user_id,
        "kind": kind,
        "status": status,
        "payload": payload,
        "created_at": now,
        "updated_at": now,
        "acked_at": None,
        "expires_at": expires_at(WORKFLOW_EVENTS_TTL_SECONDS, now),
    }

    result = await run_with_retry(
        "append_workflow_event",
        lambda: coll.insert_one(document),
        logger=logger,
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

    docs = await run_with_retry(
        "list_workflow_events",
        _fetch,
        logger=logger,
        retries=3,
        raise_on_failure=True,
    )
    return [_serialize_event(doc) for doc in docs or []]


async def has_terminal_workflow_event(
    *,
    owner_user_id: str,
    session_id: str,
    kind: Optional[str] = None,
) -> bool:
    coll = await get_collection(DB_NAME, WORKFLOW_EVENTS_COLLECTION)
    query: dict[str, Any] = {
        "owner_user_id": owner_user_id,
        "session_id": session_id,
        "status": {"$in": ["complete", "error"]},
    }
    if kind:
        query["kind"] = kind

    doc = await run_with_retry(
        "has_terminal_workflow_event",
        lambda: coll.find_one(query, {"_id": 1}),
        logger=logger,
        retries=3,
        raise_on_failure=False,
    )
    return bool(doc)


async def acknowledge_workflow_event(
    *,
    owner_user_id: str,
    event_id: str,
) -> bool:
    object_id = _normalize_object_id(event_id)
    if object_id is None:
        return False

    coll = await get_collection(DB_NAME, WORKFLOW_EVENTS_COLLECTION)
    now = now_utc()

    result = await run_with_retry(
        "acknowledge_workflow_event",
        lambda: coll.update_one(
            {"_id": object_id, "owner_user_id": owner_user_id},
            {
                "$set": {
                    "acked_at": now,
                    "updated_at": now,
                    "expires_at": expires_at(WORKFLOW_EVENTS_TTL_SECONDS, now),
                }
            },
        ),
        logger=logger,
        retries=3,
        raise_on_failure=False,
    )

    if result is None:
        return False
    matched_count = getattr(result, "matched_count", 0)
    return matched_count > 0
