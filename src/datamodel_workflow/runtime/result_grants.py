"""Mongo metadata for explicit revocable grants; result bytes stay in their authority."""

import json
from collections.abc import Callable
from typing import Any

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.pipeline.result_grants import (
    ResultGrant,
    ResultGrantUnavailable,
)


class ResultGrants:
    def __init__(
        self, database: Any, *, is_enabled: Callable[[], bool] = lambda: False
    ) -> None:
        self.database = database
        self.is_enabled = is_enabled

    @property
    def collection(self) -> Any:
        return self.database["result_grants"]

    @property
    def enabled(self) -> bool:
        return self.is_enabled()

    def require_enabled(self) -> None:
        if not self.enabled:
            raise InvalidRequest(
                "Result sharing is disabled", code="pipeline.grant_disabled"
            )

    @staticmethod
    def decode(row: dict[str, Any]) -> ResultGrant:
        return ResultGrant.model_validate_json(
            json.dumps({key: value for key, value in row.items() if key != "_id"})
        )

    async def save(self, grant: ResultGrant) -> ResultGrant:
        self.require_enabled()
        row = {
            "_id": json_sha256((grant.producer.model_dump(), grant.grant_id)),
            **grant.model_dump(mode="json"),
        }
        try:
            await self.collection.insert_one(row)
        except DuplicateKeyError:
            existing = await self.collection.find_one({"_id": row["_id"]})
            if existing != row:
                raise InvalidRequest(
                    "Grant operation records another selection",
                    code="pipeline.grant_conflict",
                ) from None
        return grant

    async def require(
        self, reference: ArtifactRef, recipient: ThreadScope
    ) -> ResultGrant:
        self.require_enabled()
        row = await self.collection.find_one(
            {
                "reference": reference.model_dump(mode="json"),
                "recipient": recipient.model_dump(mode="json"),
                "revoked": False,
            }
        )
        if row is None:
            raise ResultGrantUnavailable("Exact result grant does not exist")
        grant = self.decode(row)
        grant.require_recipient(reference, recipient)
        return grant

    async def revoke(self, grant_id: str, producer: ThreadScope) -> ResultGrant:
        self.require_enabled()
        row = await self.collection.find_one_and_update(
            {
                "_id": json_sha256((producer.model_dump(), grant_id)),
                "producer": producer.model_dump(mode="json"),
            },
            {"$set": {"revoked": True}},
            return_document=ReturnDocument.AFTER,
        )
        if row is None:
            raise ResourceNotFound("Owned result grant does not exist")
        return self.decode(row)
