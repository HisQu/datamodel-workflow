"""Durable operation journal for GitHub/Mongo publication recovery."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast

from pymongo.errors import DuplicateKeyError

from ..ontology_versions import normalize_branch_slug, version_sort_key


class MongoPublicationOperations:
    def __init__(self, database: Any, *, registry_collection: str) -> None:
        self.collection = database["publication_operations"]
        self.registry = database[registry_collection]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index([("repository", 1), ("tag", 1)], unique=True)

    async def begin(self, operation_id: str, payload: Mapping[str, str]) -> Mapping[str, str]:
        if not operation_id:
            raise ValueError("operation_id is required")
        await self.ensure_indexes()
        try:
            now = datetime.now(UTC)
            await self.collection.insert_one({"_id": operation_id, **payload,
                                              "created_at": now,
                                              "commit_time": now.isoformat()})
        except DuplicateKeyError:
            pass
        stored = await self.collection.find_one({"_id": operation_id})
        if stored is None or any(stored.get(key) != value for key, value in payload.items()):
            raise ValueError("operation ID or version tag belongs to another candidate")
        return cast(Mapping[str, str], stored)

    async def record_commit(self, operation_id: str, commit: str) -> None:
        await self.collection.update_one({"_id": operation_id, "$or": [
            {"commit": {"$exists": False}}, {"commit": commit}]},
            {"$set": {"commit": commit}})
        stored = await self.collection.find_one({"_id": operation_id})
        if stored is None or stored.get("commit") != commit:
            raise ValueError("publication operation commit changed")

    async def record_tag(self, operation_id: str) -> None:
        await self.collection.update_one({"_id": operation_id},
                                         {"$set": {"tag_created": True}})

    async def record_latest(self, operation_id: str) -> None:
        stored = await self.collection.find_one({"_id": operation_id})
        if stored is None or not stored.get("tag_created"):
            raise ValueError("version cannot advance before tag exists")
        if stored.get("latest_updated"):
            return
        slug = normalize_branch_slug(stored["branch"])
        version = stored["version"]
        for _ in range(8):
            current = await self.registry.find_one({"branch_slug": slug})
            if current is None:
                raise ValueError("publication branch registry record is absent")
            prior = current.get("latest_version")
            if prior and version_sort_key(str(prior)) >= version_sort_key(version):
                break
            result = await self.registry.update_one(
                {"branch_slug": slug, "latest_version": prior},
                {"$set": {"latest_version": version, "updated_at": datetime.now(UTC)}})
            if result.modified_count:
                break
        else:
            raise RuntimeError("branch version changed during publication recovery")
        await self.collection.update_one({"_id": operation_id},
                                         {"$set": {"latest_updated": True}})
