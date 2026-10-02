"""Normalize and persist one portrait on its authenticated owner's user record."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from bson import Binary
from MongoDBAPI.database_connector import get_collection
from pymongo import ReturnDocument

from datamodel_workflow.runtime.settings.deployment import load_database_settings
from ..core.errors import ResourceNotFound
from ..profile_portrait import PortraitPolicy, normalize_portrait


async def update_portrait(
    owner_id: object, raw: bytes | None, policy: PortraitPolicy
) -> tuple[dict[str, Any], bytes | None]:
    image = (
        None
        if raw is None
        else await asyncio.to_thread(normalize_portrait, raw, policy)
    )
    settings = load_database_settings()
    users = await get_collection(settings.name, settings.users_collection)
    changes: dict[str, Any] = {"$set": {"updated_at": datetime.now(UTC)}}
    if image is None:
        changes["$unset"] = {"portrait_data": ""}
    else:
        changes["$set"]["portrait_data"] = Binary(image)
    updated: dict[str, Any] | None = await users.find_one_and_update(
        {"_id": owner_id}, changes, return_document=ReturnDocument.AFTER
    )
    if updated is None:
        raise ResourceNotFound("profile_not_found")
    return updated, image
