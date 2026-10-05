"""One private Mongo workspace aggregate per project and owner."""

import json
from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.projects.administration import ProjectConflict
from datamodel_workflow.projects.user_preferences import (
    UserPreferencesService,
    UserWorkspacePreferencesPolicy,
    UserWorkspaceRevision,
    WorkspaceAggregate,
    WorkspaceOperation,
    WorkspaceSave,
)
from .settings.application import ApplicationSettings
from .pipeline_results import PipelineResults


class MongoUserPreferences:
    def __init__(self, database: Any, policy: UserWorkspacePreferencesPolicy) -> None:
        self.collection = database["user_workspace_preferences"]
        self.policy = policy

    @staticmethod
    def key(scope: ThreadScope) -> dict[str, str]:
        identity = {"owner_id": scope.owner_id, "project_id": scope.project_id}
        return {"_id": json_sha256(identity), **identity}

    async def read(self, scope: ThreadScope) -> WorkspaceAggregate:
        row = await self.collection.find_one(self.key(scope))
        return (
            WorkspaceAggregate(current=UserWorkspaceRevision(**scope.model_dump()))
            if row is None
            else WorkspaceAggregate.model_validate_json(json.dumps(row["payload"]))
        )

    async def save(
        self,
        current: WorkspaceAggregate,
        command: WorkspaceSave,
        saved: UserWorkspaceRevision,
    ) -> UserWorkspaceRevision:
        operations = (
            *current.operations,
            WorkspaceOperation(
                operation_id=command.operation_id,
                request_sha256=json_sha256(command.model_dump(mode="json")),
                saved=saved,
            ),
        )[-self.policy.operation_history_limit :]
        aggregate = WorkspaceAggregate(current=saved, operations=operations)
        if len(aggregate.model_dump_json().encode()) > self.policy.max_aggregate_bytes:
            raise InvalidRequest(
                "Workspace replay history exceeds the installed byte limit",
                code="preferences.limit",
            )
        row = {**self.key(saved), "payload": aggregate.model_dump(mode="json")}
        try:
            if command.expected_revision == 0:
                await self.collection.insert_one(row)
            else:
                changed = await self.collection.find_one_and_update(
                    {
                        **self.key(saved),
                        "payload.current.revision": command.expected_revision,
                    },
                    {"$set": {"payload": row["payload"]}},
                    return_document=ReturnDocument.AFTER,
                )
                if changed is None:
                    raise ProjectConflict(
                        "Workspace preferences revision changed",
                        code="preferences.revision_conflict",
                    )
        except (DuplicateKeyError, ProjectConflict):
            replay = (await self.read(saved)).replay(command)
            if replay is not None:
                return replay
            raise ProjectConflict(
                "Workspace preferences revision changed",
                code="preferences.revision_conflict",
            ) from None
        return saved


def build_user_preferences_service(
    settings: ApplicationSettings,
    database: Any,
    thread_revisions: Callable[
        [ThreadScope, tuple[str, ...]], Awaitable[dict[str, int]]
    ],
    results: PipelineResults,
) -> UserPreferencesService:
    policy = settings.workspace_preferences
    return UserPreferencesService(
        MongoUserPreferences(database, policy),
        thread_revisions,
        policy,
        check_result=partial(results.lookup, check_sources=results.readonly_sources),
    )
