"""Durable operation journal for GitHub/Mongo publication recovery."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast

from pymongo.errors import DuplicateKeyError

from datamodel_workflow.datamodel.sources.versions import (
    normalize_branch_slug,
    version_sort_key,
)
from datamodel_workflow.datamodel.sources.branches import BranchRelease
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    stored_data_errors,
)


class MongoPublicationOperations:
    def __init__(self, database: Any, *, registry_collection: str) -> None:
        self.collection = database["publication_operations"]
        self.registry = database[registry_collection]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index([("repository", 1), ("tag", 1)], unique=True)

    async def begin(
        self, operation_id: str, payload: Mapping[str, str]
    ) -> Mapping[str, str]:
        if not operation_id:
            raise InvalidRequest(
                "operation_id is required", code="publication.operation.id_required"
            )
        await self.ensure_indexes()
        collided = False
        try:
            now = datetime.now(UTC)
            await self.collection.insert_one(
                {
                    "_id": operation_id,
                    **payload,
                    "created_at": now,
                    "commit_time": now.isoformat(),
                }
            )
        except DuplicateKeyError:
            collided = True
        stored = await self.collection.find_one({"_id": operation_id})
        if stored is None:
            if collided:
                raise InvalidRequest(
                    "operation ID or version tag belongs to another candidate",
                    code="publication.operation.candidate_conflict",
                )
            raise IntegrityViolation(
                "new publication operation is absent from its journal"
            )
        if any(stored.get(key) != value for key, value in payload.items()):
            raise InvalidRequest(
                "operation ID or version tag belongs to another candidate",
                code="publication.operation.candidate_conflict",
            )
        return cast(Mapping[str, str], stored)

    async def record_commit(self, operation_id: str, commit: str) -> None:
        await self.collection.update_one(
            {
                "_id": operation_id,
                "$or": [{"commit": {"$exists": False}}, {"commit": commit}],
            },
            {"$set": {"commit": commit}},
        )
        stored = await self.collection.find_one({"_id": operation_id})
        if stored is None:
            raise ResourceNotFound("publication operation was not found")
        if stored.get("commit") != commit:
            raise IntegrityViolation("publication operation commit changed")

    async def record_tag(self, operation_id: str) -> None:
        result = await self.collection.update_one(
            {"_id": operation_id}, {"$set": {"tag_created": True}}
        )
        if not result.matched_count:
            raise ResourceNotFound("publication operation was not found")

    async def record_latest(self, operation_id: str) -> None:
        stored = await self.collection.find_one({"_id": operation_id})
        if stored is None:
            raise ResourceNotFound("publication operation was not found")
        if not stored.get("tag_created"):
            raise IntegrityViolation("version cannot advance before tag exists")
        if stored.get("latest_updated"):
            return
        if any(
            not isinstance(stored.get(key), str) or not stored[key]
            for key in ("project", "repository", "branch", "version")
        ):
            raise IntegrityViolation(
                "publication operation has invalid branch or version"
            )
        with stored_data_errors():
            slug = normalize_branch_slug(stored["branch"])
            version_sort_key(stored["version"])
        version = stored["version"]
        selector = {
            "project_id": stored["project"],
            "repository": stored["repository"],
            "branch_slug": slug,
        }
        changes: dict[str, Any] = {
            "latest_version": version,
            "updated_at": datetime.now(UTC),
        }
        if stored.get("commit"):
            with stored_data_errors():
                release = BranchRelease(
                    version=version, tag=stored["tag"], commit_sha=stored["commit"]
                )
            changes["latest_release"] = release.model_dump(mode="json")
        for _ in range(8):
            current = await self.registry.find_one(selector)
            if current is None:
                raise ResourceNotFound("publication branch registry record is absent")
            prior = current.get("latest_version")
            with stored_data_errors():
                already_current = bool(prior) and version_sort_key(
                    str(prior)
                ) >= version_sort_key(version)
            if already_current:
                break
            result = await self.registry.update_one(
                {**selector, "latest_version": prior},
                {"$set": changes},
            )
            if result.modified_count:
                break
        else:
            raise RuntimeError("branch version changed during publication recovery")
        await self.collection.update_one(
            {"_id": operation_id}, {"$set": {"latest_updated": True}}
        )
