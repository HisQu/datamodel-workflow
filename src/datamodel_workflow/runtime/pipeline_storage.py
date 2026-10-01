"""Mongo adapter for recipe threads and frozen content-addressed run bytes."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pymongo import ReturnDocument

from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel_snapshots.content_cache import AsyncSnapshotBlobs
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
)


class PipelineStore:
    """One CAS envelope and the existing content-addressed byte store."""

    def __init__(self, database: Any) -> None:
        self.database = database
        self.threads = database["threads"]
        self.blobs = AsyncSnapshotBlobs(database)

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
        self, scope: ThreadScope, *, limit: int = 100
    ) -> tuple[RecipeThread, ...]:
        rows = (
            await self.threads.find(
                {
                    "owner_id": scope.owner_id,
                    "project_id": scope.project_id,
                    "recipe_id": {"$exists": True},
                }
            )
            .sort("_id", -1)
            .limit(limit)
            .to_list(limit)
        )
        return tuple(self._decode(row) for row in rows)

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
    ) -> RecipeThread:
        item = PipelineItem(
            sequence=len(thread.items) + 1,
            created_at=datetime.now(UTC).isoformat(),
            actor_id=actor_id,
            body=body,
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
                    "updated_at": datetime.now(UTC).isoformat(),
                },
            },
            return_document=ReturnDocument.AFTER,
            session=session,
        )
        if row is None:
            raise PipelineConflict()
        return self._decode(row)

    async def claim(self) -> RecipeThread | None:
        candidate = await self.threads.find_one(
            {"status": "queued", "recipe_id": {"$exists": True}},
            sort=[("batch_id", 1), ("_id", 1)],
        )
        if candidate is None:
            return None
        thread = self._decode(candidate)
        try:
            return await self.append(
                thread,
                StatusBody(status="running"),
                actor_id="dmw",
                changes={"status": "running", "claim_token": uuid4().hex},
            )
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
                content = await self.blobs.get_blob(item.body.payload_sha256)
                if content is None:
                    raise IntegrityViolation("Checkpoint bytes are missing")
                checkpoint = Checkpoint.model_validate_json(content)
                if (
                    checkpoint.run_id != item.body.run_id
                    or checkpoint.ordinal != item.body.ordinal
                ):
                    raise IntegrityViolation("Checkpoint differs from recorded pointer")
                result.append(checkpoint)
        return tuple(result)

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
            return await self.append(thread, body, actor_id=thread.owner_id)
        async with (
            self.database.client.start_session() as session,
            await session.start_transaction(),
        ):
            await self.append(thread, body, actor_id=thread.owner_id, session=session)
            return await self.create(child, session=session)
