import os
import logging
from typing import Any, Optional

from MongoDBAPI.database_connector import get_collection

from .mongo_resilience import expires_at, now_utc, run_with_retry


DB_NAME = os.getenv("MONGO_DB", "UserData")
PROGRESS_COLLECTION = os.getenv("WORKFLOW_PROGRESS_COLLECTION", "workflow_progress")
PROGRESS_TTL_SECONDS = int(os.getenv("WORKFLOW_PROGRESS_TTL_SECONDS", "21600"))
TTL_INDEX_NAME = "workflow_progress_expires_at_ttl"
logger = logging.getLogger(__name__)


def _update_applied(update_result: Any) -> bool:
    """
    Return True if an update operation actually matched at least one document.
    PyMongo returns UpdateResult with matched_count; if unavailable, treat as unknown/True.
    """
    if update_result is None:
        return False
    matched_count = getattr(update_result, "matched_count", None)
    if matched_count is None:
        return True
    return matched_count > 0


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
    now = now_utc()
    await run_with_retry(
        "create_progress_session",
        lambda: coll.replace_one(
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
                "expires_at": expires_at(PROGRESS_TTL_SECONDS, now),
            },
            upsert=True,
        ),
        logger=logger,
        retries=5,
        raise_on_failure=True,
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
    now = now_utc()
    result = await run_with_retry(
        "update_progress",
        lambda: coll.update_one(
            {"_id": session_id, "owner_user_id": owner_user_id},
            {
                "$set": {
                    "step": step,
                    "percent": percent,
                    "updated_at": now,
                    "expires_at": expires_at(PROGRESS_TTL_SECONDS, now),
                }
            },
        ),
        logger=logger,
        retries=4,
        raise_on_failure=False,
    )
    if not _update_applied(result):
        logger.error(
            "Progress update not applied (session='%s', owner='%s'). "
            "Session may be missing or owner mismatch.",
            session_id,
            owner_user_id,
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
    now = now_utc()
    terminal_result = result
    update_result = await run_with_retry(
        "finalize_progress",
        lambda: coll.update_one(
            {"_id": session_id, "owner_user_id": owner_user_id},
            {
                "$set": {
                    "step": step,
                    "percent": percent,
                    "result": terminal_result,
                    "updated_at": now,
                    "expires_at": expires_at(PROGRESS_TTL_SECONDS, now),
                }
            },
        ),
        logger=logger,
        retries=5,
        raise_on_failure=False,
    )
    if _update_applied(update_result):
        return

    logger.error(
        "Finalize progress not applied with owner filter (session='%s', owner='%s'). "
        "Attempting recovery by session id only.",
        session_id,
        owner_user_id,
    )

    recovery_result = await run_with_retry(
        "finalize_progress_recovery",
        lambda: coll.update_one(
            {"_id": session_id},
            {
                "$set": {
                    "step": step,
                    "percent": percent,
                    "result": terminal_result,
                    "updated_at": now,
                    "expires_at": expires_at(PROGRESS_TTL_SECONDS, now),
                }
            },
        ),
        logger=logger,
        retries=3,
        raise_on_failure=False,
    )

    if _update_applied(recovery_result):
        logger.warning(
            "Recovered finalize_progress using session id only (session='%s').",
            session_id,
        )
    else:
        logger.error(
            "Failed to recover finalize_progress (session='%s'). Terminal payload likely missing.",
            session_id,
        )


async def get_progress(
    *,
    session_id: str,
    owner_user_id: str,
) -> Optional[dict[str, Any]]:
    """Fetch progress for the given user/session."""
    coll = await get_collection(DB_NAME, PROGRESS_COLLECTION)
    return await run_with_retry(
        "get_progress",
        lambda: coll.find_one({"_id": session_id, "owner_user_id": owner_user_id}),
        logger=logger,
        retries=3,
        raise_on_failure=True,
    )
