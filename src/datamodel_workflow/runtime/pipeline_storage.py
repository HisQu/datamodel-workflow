"""Mongo adapter for recipe threads and frozen content-addressed run bytes."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pymongo import ReturnDocument
from pydantic import JsonValue

from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.runtime.snapshot_content_cache import AsyncSnapshotBlobs
from datamodel_workflow.pipeline.models import Checkpoint, PreparedRun
from datamodel_workflow.threads.pipeline import (
    Body,
    CheckpointBody,
    ContinuedBody,
    SentToDesignBody,
    PipelineConflict,
    PipelineItem,
    PreparedBody,
    RecipeThread,
    StatusBody,
    ThreadOperation,
    replayed_operation,
)
from datamodel_workflow.threads.config import WorkerPolicy


class PipelineStore:
    """One CAS envelope and the existing content-addressed byte store."""

    def __init__(
        self, database: Any, *, worker_policy: WorkerPolicy = WorkerPolicy()
    ) -> None:
        self.database = database
        self.threads = database["threads"]
        self.blobs = AsyncSnapshotBlobs(database)
        self.worker_policy = worker_policy
        self._interactive_claims = 0

    async def ensure_indexes(self) -> None:
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("status", 1)]
        )

    @staticmethod
    def _query(thread_id: str, scope: ThreadScope) -> dict[str, Any]:
        return {
            "_id": thread_id,
            "owner_id": scope.owner_id,
            "project_id": scope.project_id,
        }

    @staticmethod
    def _decode(row: dict[str, Any]) -> RecipeThread:
        return RecipeThread.model_validate_json(
            json.dumps({key: value for key, value in row.items() if key != "_id"})
        )

    async def get(self, thread_id: str, scope: ThreadScope) -> RecipeThread:
        row = await self.threads.find_one(self._query(thread_id, scope))
        if row is None:
            raise ResourceNotFound("Thread does not exist")
        return self._decode(row)

    async def create(self, thread: RecipeThread, session: Any = None) -> RecipeThread:
        await self.threads.insert_one(
            {"_id": thread.thread_id, **thread.model_dump(mode="json")}, session=session
        )
        return thread

    async def list(
        self,
        scope: ThreadScope,
        *,
        limit: int = 100,
        branch: str | None = None,
        recipe_id: str | None = None,
        document_id: str | None = None,
        status: str | None = None,
        before: str | None = None,
    ) -> tuple[RecipeThread, ...]:
        query: dict[str, Any] = {
            "owner_id": scope.owner_id,
            "project_id": scope.project_id,
            "recipe_id": {"$exists": True},
        }
        query.update(
            {
                key: value
                for key, value in (
                    ("branch", branch),
                    ("recipe_id", recipe_id),
                    ("document_ids", document_id),
                )
                if value is not None
            }
        )
        if status is not None:
            if status == "needs_input":
                query["status"] = {"$in": ["draft", "invalid"]}
            elif status == "needs_review":
                query["status"] = "paused"
            else:
                query[
                    "terminal_outcome"
                    if status
                    in {"completed", "accepted", "rejected", "changes_requested"}
                    else "status"
                ] = status
        if before is not None:
            query["_id"] = {"$lt": before}
        rows = (
            await self.threads.find(query, {"items": {"$slice": 1}})
            .sort("_id", -1)
            .limit(limit)
            .to_list(limit)
        )
        return tuple(self._decode(row) for row in rows)

    async def history(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        after_sequence: int = 0,
        limit: int = 100,
    ) -> RecipeThread:
        row = await self.threads.find_one(
            self._query(thread_id, scope),
            {"items": {"$slice": [after_sequence, limit]}},
        )
        if row is None:
            raise ResourceNotFound("Thread does not exist")
        return self._decode(row)

    async def save_prepared(
        self, thread: RecipeThread, prepared: PreparedRun
    ) -> RecipeThread:
        address = await self.blobs.put_blob(prepared.model_dump_json().encode())
        body = PreparedBody(
            run_id=prepared.run_id,
            payload_sha256=address,
            input_sha256=prepared.input_sha256,
            closure_sha256=prepared.snapshot.closure_sha256,
        )
        return await self.append(
            thread,
            body,
            actor_id=thread.owner_id,
            changes={
                "prepared": body.model_dump(mode="json"),
                "status": "queued",
                "terminal_outcome": None,
                "documents": [
                    source.document.model_dump(mode="json")
                    for source in prepared.documents
                ],
            },
        )

    async def enqueue(
        self,
        prepared: PreparedRun,
        *,
        branch: str,
        batch_id: str | None = None,
        session: Any = None,
    ) -> RecipeThread:
        address = await self.blobs.put_blob(prepared.model_dump_json().encode())
        body = PreparedBody(
            run_id=prepared.run_id,
            payload_sha256=address,
            input_sha256=prepared.input_sha256,
            closure_sha256=prepared.snapshot.closure_sha256,
        )
        thread = RecipeThread(
            **prepared.scope.model_dump(),
            thread_id=prepared.run_id,
            branch=branch,
            recipe_id=prepared.recipe.id,
            revision=1,
            status="queued",
            prepared=body,
            documents=tuple(source.document for source in prepared.documents),
            document_ids=tuple(
                source.document.document_id for source in prepared.documents
            ),
            items=(
                PipelineItem(
                    sequence=1,
                    created_at=datetime.now(UTC).isoformat(),
                    actor_id=prepared.scope.owner_id,
                    body=body,
                ),
            ),
            batch_id=batch_id,
        )
        await self.threads.insert_one(
            {"_id": thread.thread_id, **thread.model_dump(mode="json")}, session=session
        )
        return thread

    async def prepared_for(self, thread: RecipeThread) -> PreparedRun:
        if thread.prepared is None:
            raise IntegrityViolation("Thread has no prepared run")
        content = await self.blobs.get_blob(thread.prepared.payload_sha256)
        if content is None:
            raise IntegrityViolation("Prepared run bytes are missing")
        prepared = PreparedRun.model_validate_json(content)
        if (
            prepared.scope
            != ThreadScope(project_id=thread.project_id, owner_id=thread.owner_id)
            or prepared.run_id != thread.prepared.run_id
            or prepared.input_sha256 != thread.prepared.input_sha256
            or prepared.snapshot.closure_sha256 != thread.prepared.closure_sha256
        ):
            raise IntegrityViolation("Prepared run differs from thread identity")
        return prepared

    async def append(
        self,
        thread: RecipeThread,
        body: Body,
        *,
        actor_id: str,
        changes: dict[str, Any] | None = None,
        session: Any = None,
        operation_id: str | None = None,
        operation_payload: dict[str, JsonValue] | None = None,
    ) -> RecipeThread:
        if operation_id is not None:
            replay = replayed_operation(
                thread, operation_id, operation_payload or body.model_dump(mode="json")
            )
            if replay is not None:
                return replay
        stamp = datetime.now(UTC).isoformat()
        operation = None
        if operation_id is not None:
            operation = ThreadOperation(
                operation_id=operation_id,
                request_sha256=json_sha256(
                    operation_payload or body.model_dump(mode="json")
                ),
                state={
                    **thread.model_dump(mode="json", exclude={"items", "intent"}),
                    **{
                        key: value
                        for key, value in (changes or {}).items()
                        if key != "intent"
                    },
                    "revision": thread.revision + 1,
                    "updated_at": stamp,
                },
            )
        item = PipelineItem(
            sequence=len(thread.items) + 1,
            created_at=stamp,
            actor_id=actor_id,
            body=body,
            operation=operation,
        )
        query = {
            **self._query(thread.thread_id, thread),
            "revision": thread.revision,
            "claim_token": thread.claim_token,
        }
        row = await self.threads.find_one_and_update(
            query,
            {
                "$push": {"items": item.model_dump(mode="json")},
                "$inc": {"revision": 1},
                "$set": {
                    **(changes or {}),
                    "updated_at": stamp,
                },
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        if row is None:
            if operation_id is not None:
                current = await self.get(thread.thread_id, thread)
                replay = replayed_operation(
                    current,
                    operation_id,
                    operation_payload or body.model_dump(mode="json"),
                )
                if replay is not None:
                    return replay
            raise PipelineConflict()
        return self._decode(row)

    async def claim(self) -> RecipeThread | None:
        batch_first = self._interactive_claims >= self.worker_policy.interactive_burst
        candidate = None
        for batch in (batch_first, not batch_first):
            candidate = await self.threads.find_one(
                {
                    "status": "queued",
                    "recipe_id": {"$exists": True},
                    "batch_id": {"$ne": None} if batch else None,
                },
                sort=[("created_at", 1), ("_id", 1)],
            )
            if candidate is not None:
                break
        if candidate is None:
            return None
        thread = self._decode(candidate)
        try:
            claimed = await self.append(
                thread,
                StatusBody(status="running"),
                actor_id="dmw",
                changes={"status": "running", "claim_token": uuid4().hex},
            )
            self._interactive_claims = (
                0 if thread.batch_id is not None else self._interactive_claims + 1
            )
            return claimed
        except PipelineConflict:
            return None

    async def checkpoints(self, thread: RecipeThread) -> tuple[Checkpoint, ...]:
        result = []
        for item in thread.items:
            if (
                isinstance(item.body, CheckpointBody)
                and thread.prepared is not None
                and item.body.run_id == thread.prepared.run_id
            ):
                result.append(await self._checkpoint(item.body))
        return tuple(result)

    async def _checkpoint(self, body: CheckpointBody) -> Checkpoint:
        content = await self.blobs.get_blob(body.payload_sha256)
        if content is None:
            raise IntegrityViolation("Checkpoint bytes are missing")
        checkpoint = Checkpoint.model_validate_json(content)
        if checkpoint.run_id != body.run_id or checkpoint.ordinal != body.ordinal:
            raise IntegrityViolation("Checkpoint differs from recorded pointer")
        return checkpoint

    async def latest_checkpoint(self, thread: RecipeThread) -> Checkpoint | None:
        if thread.prepared is None:
            return None
        cursor = await self.threads.aggregate(
            [
                {"$match": self._query(thread.thread_id, thread)},
                {
                    "$project": {
                        "items": {
                            "$slice": [
                                {
                                    "$filter": {
                                        "input": "$items",
                                        "as": "item",
                                        "cond": {
                                            "$and": [
                                                {
                                                    "$eq": [
                                                        "$$item.body.type",
                                                        "checkpoint",
                                                    ]
                                                },
                                                {
                                                    "$eq": [
                                                        "$$item.body.run_id",
                                                        thread.prepared.run_id,
                                                    ]
                                                },
                                                {
                                                    "$lte": [
                                                        "$$item.sequence",
                                                        thread.revision,
                                                    ]
                                                },
                                            ]
                                        },
                                    }
                                },
                                -1,
                            ]
                        }
                    }
                },
            ]
        )
        rows = await cursor.to_list(length=1)
        if not rows or not rows[0]["items"]:
            return None
        body = CheckpointBody.model_validate(rows[0]["items"][0]["body"])
        return await self._checkpoint(body)

    async def recover_interrupted(self) -> None:
        async for row in self.threads.find(
            {"status": "running", "recipe_id": {"$exists": True}}
        ):
            thread = self._decode(row)
            await self.append(
                thread,
                StatusBody(status="failed", reason="worker_interrupted"),
                actor_id="dmw",
                changes={"status": "failed", "claim_token": None},
            )

    async def continue_thread(
        self,
        thread: RecipeThread,
        body: ContinuedBody | SentToDesignBody,
        child: RecipeThread | None,
    ) -> RecipeThread:
        if child is None:
            changes = (
                {"intent": body.context.intent}
                if isinstance(body, ContinuedBody) and body.context is not None
                else None
            )
            return await self.append(
                thread, body, actor_id=thread.owner_id, changes=changes
            )
        async with (
            self.database.client.start_session() as session,
            await session.start_transaction(),
        ):
            await self.append(thread, body, actor_id=thread.owner_id, session=session)
            return await self.create(child, session=session)
