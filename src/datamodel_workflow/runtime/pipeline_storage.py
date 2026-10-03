"""Mongo adapter for recipe threads and frozen content-addressed run bytes."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pymongo import ReturnDocument
from pydantic import JsonValue

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    ResourceNotFound,
    InvalidRequest,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.runtime.snapshot_content_cache import AsyncSnapshotBlobs
from datamodel_workflow.pipeline.models import Checkpoint, PreparedRun
from datamodel_workflow.threads.pipeline import (
    Body,
    CheckpointBody,
    CreatedBody,
    ContinuedBody,
    SentToDesignBody,
    PipelineConflict,
    PipelineItem,
    PreparedBody,
    RecipeThread,
    StatusBody,
    ThreadOperation,
    replayed_operation,
    new_thread,
)
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.projects.user_preferences import (
    UserWorkspacePreferences,
    UserWorkspacePreferencesPolicy,
)
from datamodel_workflow.threads.thread_queries import (
    ThreadListQuery,
    ThreadInboxEntry,
    ThreadInboxPage,
    ThreadPageCursor,
    thread_name,
    selected_thread_statuses,
)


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
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("batch_id", 1)]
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

    async def thread_revisions(
        self, scope: ThreadScope, identities: tuple[str, ...]
    ) -> dict[str, int]:
        if not identities:
            return {}
        rows = await self.threads.find(
            {
                "owner_id": scope.owner_id,
                "project_id": scope.project_id,
                "_id": {"$in": list(identities)},
            },
            {"_id": 1, "revision": 1},
        ).to_list(length=len(identities))
        revisions = {row["_id"]: row["revision"] for row in rows}
        if set(revisions) != set(identities):
            raise ResourceNotFound("A referenced private thread does not exist")
        return revisions

    @staticmethod
    def _batch_selection(
        scope: ThreadScope, *, batch_id: str | None = None, branch: str | None = None
    ) -> dict[str, Any]:
        selection: dict[str, Any] = {
            **scope.model_dump(),
            "recipe_id": {"$exists": True},
            "batch_id": batch_id
            if batch_id is not None
            else {"$type": "string", "$ne": ""},
        }
        if branch is not None:
            selection["branch"] = branch
        return selection

    async def batch_members(
        self, scope: ThreadScope, batch_id: str
    ) -> tuple[RecipeThread, ...]:
        """Read the complete historical cohort; inbox and creation limits do not apply."""
        rows = (
            await self.threads.find(
                self._batch_selection(scope, batch_id=batch_id),
                {"items": {"$slice": 1}},
            )
            .sort([("created_at", 1), ("_id", 1)])
            .to_list(length=None)
        )
        if not rows:
            raise ResourceNotFound("Batch not found")
        return tuple(self._decode(row) for row in rows)

    async def batches(
        self, scope: ThreadScope, *, branch: str | None = None
    ) -> tuple[tuple[RecipeThread, ...], ...]:
        """Group only scoped batch members before returning complete cohorts."""
        stages = [
            {"$match": self._batch_selection(scope, branch=branch)},
            {"$set": {"items": {"$slice": ["$items", 1]}}},
            {"$sort": {"created_at": 1, "_id": 1}},
            {
                "$group": {
                    "_id": "$batch_id",
                    "members": {"$push": "$$ROOT"},
                    "updated_at": {"$max": "$updated_at"},
                }
            },
            {"$sort": {"updated_at": -1, "_id": -1}},
        ]
        rows = await (await self.threads.aggregate(stages)).to_list(length=None)
        return tuple(
            tuple(self._decode(member) for member in row["members"]) for row in rows
        )

    @staticmethod
    def _inbox_selection(scope: ThreadScope, query: ThreadListQuery) -> dict[str, Any]:
        selection: dict[str, Any] = {
            "owner_id": scope.owner_id,
            "project_id": scope.project_id,
            "recipe_id": {"$exists": True},
        }
        selection.update(
            {
                name: value
                for name, value in (
                    ("branch", query.branch),
                    ("recipe_id", query.recipe_id),
                    ("document_ids", query.document_id),
                    ("result_types", query.result_type),
                )
                if value is not None
            }
        )
        predicates: list[dict[str, Any]] = []
        status_options: list[dict[str, Any]] = []
        for status in selected_thread_statuses(query.status):
            if status == "needs_input":
                status_options.append(
                    {
                        "$or": [
                            {"status": {"$in": ["draft", "invalid"]}},
                            {
                                "status": "complete",
                                "terminal_outcome": "changes_requested",
                            },
                        ]
                    }
                )
            else:
                status_options.append(
                    {
                        "terminal_outcome"
                        if status
                        in {"completed", "accepted", "rejected", "changes_requested"}
                        else "status": "paused" if status == "needs_review" else status,
                    }
                )
        if status_options:
            predicates.append({"$or": status_options})
        if query.search and query.search.strip():
            predicates.append(
                {
                    "$or": [
                        {
                            name: {
                                "$regex": re.escape(query.search.strip()),
                                "$options": "i",
                            }
                        }
                        for name in ("intent", "recipe_id", "document_ids", "thread_id")
                    ]
                }
            )
        if predicates:
            selection["$and"] = predicates
        return selection

    @staticmethod
    def _inbox_fields(order: tuple[str, ...], name_limit: int) -> dict[str, Any]:
        initial_name = {
            "$let": {
                "vars": {"first": {"$arrayElemAt": ["$items", 0]}},
                "in": {
                    "$ifNull": [
                        "$$first.body.intent",
                        {
                            "$ifNull": [
                                "$$first.body.context.intent",
                                {"$ifNull": ["$$first.body.reason", "$recipe_id"]},
                            ]
                        },
                    ]
                },
            }
        }
        rank = {"$indexOfArray": [{"$literal": list(order)}, "$thread_id"]}
        return {
            "_display_name": {
                "$substrCP": [
                    {
                        "$arrayElemAt": [
                            {
                                "$split": [
                                    {
                                        "$cond": [
                                            {"$eq": [initial_name, ""]},
                                            "$recipe_id",
                                            initial_name,
                                        ]
                                    },
                                    "\n",
                                ]
                            },
                            0,
                        ]
                    },
                    0,
                    name_limit,
                ]
            },
            "_manual_rank": {"$cond": [{"$gte": [rank, 0]}, rank, len(order)]},
        }

    @staticmethod
    def _inbox_order(query: ThreadListQuery) -> dict[str, int]:
        first = (
            {"_name": 1}
            if query.sort == "name"
            else {"_manual_rank": 1}
            if query.sort == "manual"
            else {}
        )
        return {**first, "updated_at": -1, "_id": -1}

    @staticmethod
    def _inbox_after(
        cursor: ThreadPageCursor, query: ThreadListQuery
    ) -> dict[str, Any]:
        values = {
            "_name": cursor.name,
            "_manual_rank": cursor.manual_rank,
            "updated_at": cursor.updated_at,
            "_id": cursor.thread_id,
        }
        prefix: dict[str, Any] = {}
        alternatives = []
        for name, direction in PipelineStore._inbox_order(query).items():
            alternatives.append(
                {**prefix, name: {"$gt" if direction > 0 else "$lt": values[name]}}
            )
            prefix[name] = values[name]
        return {"$or": alternatives}

    async def list_page(
        self,
        scope: ThreadScope,
        query: ThreadListQuery,
        *,
        preferences: UserWorkspacePreferences = UserWorkspacePreferences(),
        policy: UserWorkspacePreferencesPolicy = UserWorkspacePreferencesPolicy(),
        cursor: str | None = None,
        before: str | None = None,
    ) -> ThreadInboxPage:
        query.require_bounds(policy)
        if cursor is not None and len(cursor) > policy.max_cursor_characters:
            raise InvalidRequest(
                "Thread cursor is too long", code="thread.cursor_invalid"
            )
        if cursor is not None and before is not None:
            raise InvalidRequest(
                "Use one thread pagination cursor", code="thread.cursor_invalid"
            )
        boundary = ThreadPageCursor.decode(cursor, query, scope) if cursor else None
        if before is not None:
            anchor = await self.get(before, scope)
            boundary = ThreadPageCursor(
                query_sha256=query.identity(scope),
                thread_id=anchor.thread_id,
                name=thread_name(anchor)[: policy.max_thread_name_characters].lower(),
                updated_at=anchor.updated_at,
                manual_rank=query.manual_order.index(anchor.thread_id)
                if anchor.thread_id in query.manual_order
                else len(query.manual_order),
            )
        stages: list[dict[str, Any]] = [
            {"$match": self._inbox_selection(scope, query)},
            {
                "$set": self._inbox_fields(
                    query.manual_order, policy.max_thread_name_characters
                )
            },
            {"$set": {"_name": {"$toLower": "$_display_name"}}},
        ]
        if boundary is not None:
            stages.append({"$match": self._inbox_after(boundary, query)})
        stages.extend(
            [
                {"$sort": self._inbox_order(query)},
                {"$limit": query.limit + 1},
                {"$set": {"items": {"$slice": ["$items", 1]}}},
            ]
        )
        rows = await (await self.threads.aggregate(stages)).to_list(
            length=query.limit + 1
        )
        entries = tuple(
            self._inbox_entry(row, preferences) for row in rows[: query.limit]
        )
        next_cursor = None
        if len(rows) > query.limit:
            last = rows[query.limit - 1]
            next_cursor = ThreadPageCursor(
                query_sha256=query.identity(scope),
                thread_id=last["_id"],
                name=last["_name"],
                updated_at=last["updated_at"],
                manual_rank=last["_manual_rank"],
            ).encode()
        return ThreadInboxPage(entries=entries, next_cursor=next_cursor)

    @classmethod
    def _inbox_entry(
        cls, row: dict[str, Any], preferences: UserWorkspacePreferences
    ) -> ThreadInboxEntry:
        thread = cls._decode(
            {key: value for key, value in row.items() if not key.startswith("_")}
        )
        read_revision = preferences.read_revisions.get(thread.thread_id, 0)
        return ThreadInboxEntry(
            thread=thread,
            name=row["_display_name"],
            result_types=thread.result_types,
            read_revision=read_revision,
            unread=thread.revision > read_revision,
        )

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
        intent: str = "",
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
        documents = tuple(source.document for source in prepared.documents)
        stamp = datetime.now(UTC).isoformat()
        thread = new_thread(
            prepared.scope,
            prepared.run_id,
            CreatedBody(
                branch=branch,
                recipe_id=prepared.recipe.id,
                recipe_source=prepared.recipe.source,
                context_choice=prepared.context_choice,
                documents=documents,
                intent=intent,
            ),
            tuple(document.document_id for document in documents),
            stamp,
        )
        thread = thread.model_copy(
            update={
                "revision": 2,
                "status": "queued",
                "prepared": body,
                "batch_id": batch_id,
                "items": (
                    *thread.items,
                    PipelineItem(
                        sequence=2,
                        created_at=stamp,
                        actor_id=prepared.scope.owner_id,
                        body=body,
                    ),
                ),
            }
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
                {
                    "intent": body.context.intent,
                    "context_choice": body.context.context_choice.model_dump(
                        mode="json"
                    )
                    if body.context.context_choice is not None
                    else None,
                }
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
