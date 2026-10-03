"""Mongo project aggregate persistence and trusted effective policy resolution."""

import json
import re
from typing import Any
from bson import ObjectId
from pymongo.errors import DuplicateKeyError, OperationFailure
from datamodel_workflow.core.errors import ResourceNotFound, stored_data_errors
from datamodel_workflow.projects.administration import (
    ProjectActor,
    ProjectConflict,
    ProjectRevision,
    require_permission,
    validate_configuration,
)
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.projects.permissions import Permission
from datamodel_workflow.projects.service import ProjectService
from .settings.application import ApplicationSettings
from .settings.deployment import load_database_settings


def decode_revision(row: dict[str, Any] | None) -> ProjectRevision | None:
    if row is None:
        return None
    with stored_data_errors():
        return ProjectRevision.model_validate_json(json.dumps(row["payload"]))


class MongoProjectStore:
    def __init__(self, database: Any) -> None:
        self.database = database
        self.heads = database["project_settings_heads"]
        self.revisions = database["project_settings_revisions"]

    async def ensure_indexes(self) -> None:
        await self.revisions.create_index(
            [("project_id", 1), ("revision", 1)], unique=True
        )
        await self.revisions.create_index(
            [("project_id", 1), ("operation_id", 1)], unique=True
        )

    async def current(self, project_id: str) -> ProjectRevision | None:
        return decode_revision(await self.heads.find_one({"_id": project_id}))

    async def operation(
        self, project_id: str, operation_id: str
    ) -> ProjectRevision | None:
        return decode_revision(
            await self.revisions.find_one(
                {"project_id": project_id, "operation_id": operation_id}
            )
        )

    async def history(
        self, project_id: str, after: int, limit: int
    ) -> tuple[ProjectRevision, ...]:
        rows = (
            await self.revisions.find(
                {"project_id": project_id, "revision": {"$gt": after}}
            )
            .sort("revision", 1)
            .limit(limit)
            .to_list(length=limit)
        )
        return tuple(item for row in rows if (item := decode_revision(row)) is not None)

    async def save(self, revision: ProjectRevision, expected_revision: int) -> None:
        row = {
            "project_id": revision.project_id,
            "revision": revision.revision,
            "operation_id": revision.operation_id,
            "payload": revision.model_dump(mode="json"),
        }
        try:
            async with (
                self.database.client.start_session() as session,
                await session.start_transaction(),
            ):
                if expected_revision == 0:
                    await self.heads.insert_one(
                        {"_id": revision.project_id, **row}, session=session
                    )
                else:
                    changed = await self.heads.replace_one(
                        {"_id": revision.project_id, "revision": expected_revision},
                        {"_id": revision.project_id, **row},
                        session=session,
                    )
                    if not changed.matched_count:
                        raise ProjectConflict(
                            "Project revision changed; refresh and retry"
                        )
                await self.revisions.insert_one(row, session=session)
        except DuplicateKeyError:
            raise ProjectConflict(
                "Project revision or operation already exists"
            ) from None
        except OperationFailure as error:
            if error.code in {112, 244, 251}:
                raise ProjectConflict(
                    "Concurrent project update; retry the same operation"
                ) from None
            raise


class MongoProjectAccounts:
    def __init__(self, database: Any) -> None:
        self.users = database[load_database_settings().users_collection]

    @staticmethod
    def minimal(row: dict[str, Any]) -> dict[str, object]:
        return {
            "id": str(row["_id"]),
            "username": str(row.get("username", "")),
            "permission_level": int(row.get("permission_level", 0)),
        }

    async def actor(self, user_id: str) -> ProjectActor:
        identity = ObjectId(user_id) if ObjectId.is_valid(user_id) else user_id
        row = await self.users.find_one(
            {"_id": identity}, {"_id": 1, "permission_level": 1}
        )
        if row is None:
            raise ResourceNotFound("Registered account was not found")
        return ProjectActor(
            user_id=str(row["_id"]),
            permission_level=int(row.get("permission_level", 0)),
        )

    async def seed(
        self, installed: ProjectConfig, limit: int
    ) -> tuple[dict[str, object], ...]:
        selector: dict[str, Any] = {}
        allowed = installed.corpus_policy.read_user_ids
        if allowed is not None:
            identities = [
                ObjectId(user_id) if ObjectId.is_valid(user_id) else user_id
                for user_id in allowed
            ]
            selector = {
                "$or": [{"permission_level": {"$gte": 2}}, {"_id": {"$in": identities}}]
            }
        rows = (
            await self.users.find(
                selector, {"_id": 1, "username": 1, "permission_level": 1}
            )
            .sort("_id", 1)
            .limit(limit)
            .to_list(length=limit)
        )
        return tuple(self.minimal(row) for row in rows)

    async def candidates(
        self, after: str, limit: int, query: str
    ) -> tuple[dict[str, object], ...]:
        selector: dict[str, Any] = {}
        if after:
            selector["_id"] = {
                "$gt": ObjectId(after) if ObjectId.is_valid(after) else after
            }
        if query:
            selector["username"] = {"$regex": re.escape(query), "$options": "i"}
        rows = (
            await self.users.find(
                selector, {"_id": 1, "username": 1, "permission_level": 1}
            )
            .sort("_id", 1)
            .limit(limit)
            .to_list(length=limit)
        )
        return tuple(
            {
                "id": str(row["_id"]),
                "username": str(row.get("username", "")),
                "activated": int(row.get("permission_level", 0)) >= 1,
            }
            for row in rows
        )


def build_project_service(
    settings: ApplicationSettings, database: Any
) -> ProjectService:
    return ProjectService(
        MongoProjectStore(database),
        MongoProjectAccounts(database),
        lambda: settings.installation.current().project,
        settings.installation.current().project_administration,
    )


async def load_current_project_revision(
    settings: ApplicationSettings, database: Any
) -> ProjectRevision | None:
    return await MongoProjectStore(database).current(
        settings.installation.current().project.project_id
    )


async def load_current_project(
    settings: ApplicationSettings, database: Any
) -> ProjectConfig:
    installed = settings.installation.current().project
    revision = await MongoProjectStore(database).current(installed.project_id)
    if revision is not None:
        validate_configuration(revision.state.config, installed, revision.state.config)
        return revision.state.config
    return installed


async def require_project_permission(
    settings: ApplicationSettings, database: Any, owner_id: str, permission: Permission
) -> None:
    installed = settings.installation.current().project
    actor = await MongoProjectAccounts(database).actor(owner_id)
    revision = await MongoProjectStore(database).current(installed.project_id)
    require_permission(
        revision.state if revision else None, installed, actor, permission
    )


async def effective_application_settings(
    settings: ApplicationSettings, database: Any
) -> ApplicationSettings:
    installed = settings.installation.current()
    return installed.with_project(await load_current_project(installed, database))
