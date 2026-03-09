import os
from datetime import datetime, timedelta
from typing import Any, Optional

from MongoDBAPI.database_connector import get_collection


DB_NAME = os.getenv("MONGO_DB", "UserData")
PROGRESS_COLLECTION = os.getenv("WORKFLOW_PROGRESS_COLLECTION", "workflow_progress")
PROGRESS_TTL_SECONDS = int(os.getenv("WORKFLOW_PROGRESS_TTL_SECONDS", "21600"))
TTL_INDEX_NAME = "workflow_progress_expires_at_ttl"


def _now_utc() -> datetime:
    return datetime.utcnow().replace(tzinfo=None)


def _expires_at(now: Optional[datetime] = None) -> datetime:
    base = now or _now_utc()
    return base + timedelta(seconds=PROGRESS_TTL_SECONDS)


async def ensure_progress_indexes() -> None:
    """Ensure indexes for efficient lookups and automatic cleanup."""
    coll = await get_collection(DB_NAME, PROGRESS_COLLECTION)
    await coll.create_index("owner_user_id")
    await coll.create_index("kind")
    await coll.create_index("updated_at")

    existing_indexes = await coll.index_information()
    for index_name, index_data in existing_indexes.items():
        if index_data.get("key") == [("expires_at", 1)]:
            existing_ttl = index_data.get("expireAfterSeconds")
            if existing_ttl != 0:
                raise RuntimeError(
                    "Found incompatible TTL index on 'expires_at': "
                    f"index '{index_name}' has expireAfterSeconds={existing_ttl}, expected 0."
                )
            return

    await coll.create_index(
        [("expires_at", 1)],
        expireAfterSeconds=0,
        name=TTL_INDEX_NAME,
    )


async def create_progress_session(
    *,
    session_id: str,
    kind: str,
    owner_user_id: str,
    step: str,
    percent: float,
) -> None:
    """Create or replace a progress session."""
    coll = await get_collection(DB_NAME, PROGRESS_COLLECTION)
    now = _now_utc()
    await coll.replace_one(
        {"_id": session_id},
        {
            "_id": session_id,
            "kind": kind,
            "owner_user_id": owner_user_id,
            "step": step,
            "percent": percent,
            "result": None,
            "created_at": now,
            "updated_at": now,
            "expires_at": _expires_at(now),
        },
        upsert=True,
    )


async def update_progress(
    *,
    session_id: str,
    owner_user_id: str,
    step: str,
    percent: float,
) -> None:
    """Update progress for an existing session owned by the current user."""
    coll = await get_collection(DB_NAME, PROGRESS_COLLECTION)
    now = _now_utc()
    await coll.update_one(
        {"_id": session_id, "owner_user_id": owner_user_id},
        {
            "$set": {
                "step": step,
                "percent": percent,
                "updated_at": now,
                "expires_at": _expires_at(now),
            }
        },
    )


async def finalize_progress(
    *,
    session_id: str,
    owner_user_id: str,
    step: str,
    percent: float,
    result: dict[str, Any],
) -> None:
    """Finalize a session with result payload."""
    coll = await get_collection(DB_NAME, PROGRESS_COLLECTION)
    now = _now_utc()
    await coll.update_one(
        {"_id": session_id, "owner_user_id": owner_user_id},
        {
            "$set": {
                "step": step,
                "percent": percent,
                "result": result,
                "updated_at": now,
                "expires_at": _expires_at(now),
            }
        },
    )


async def get_progress(
    *,
    session_id: str,
    owner_user_id: str,
) -> Optional[dict[str, Any]]:
    """Fetch progress for the given user/session."""
    coll = await get_collection(DB_NAME, PROGRESS_COLLECTION)
    return await coll.find_one({"_id": session_id, "owner_user_id": owner_user_id})
