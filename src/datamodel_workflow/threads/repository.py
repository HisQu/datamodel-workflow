"""Scoped thread documents and replayable append-only items on standalone Mongo."""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any, Literal, cast
from uuid import uuid4

from bson import BSON
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..text_references import DocumentRef, ReferenceId
from .models import (
    Attempt, Draft, ModellingDraftRef, Status, ThreadCreate, ThreadScope, transition_status,
)

MongoDocument = dict[str, Any]
MONGO_DOCUMENT_BUDGET = 15 * 1024 * 1024


def check_document_budget(document: MongoDocument, *, label: str = "workflow") -> None:
    if len(BSON.encode(document)) > MONGO_DOCUMENT_BUDGET:
        raise ValueError(f"{label} exceeds the MongoDB document storage budget")


class ThreadConflict(RuntimeError):
    def __init__(self, reason: str, current: MongoDocument | None = None) -> None:
        super().__init__(reason)
        self.current = current


class ThreadRevisionConflict(ThreadConflict):
    """The expected revision lost an optimistic write race."""


class ThreadRepository:
    def __init__(self, database: Any) -> None:
        self.threads: Any = database["threads"]
        self.items: Any = database["thread_items"]

    async def ensure_indexes(self) -> None:
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("status", 1), ("updated_at", -1)]
        )
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("updated_at", -1), ("_id", -1)]
        )
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("branch", 1),
             ("updated_at", -1), ("_id", -1)]
        )
        await self.threads.create_index([("project_id", 1), ("documents.document_id", 1)])
        await self.threads.create_index([
            ("owner_id", 1), ("project_id", 1), ("branch", 1),
            ("documents.corpus_id", 1), ("documents.document_id", 1),
            ("updated_at", -1), ("_id", -1),
        ])
        await self.items.create_index([("thread_id", 1), ("sequence", 1)], unique=True)
        await self.items.create_index([("thread_id", 1), ("item_id", 1)], unique=True)
        await self.items.create_index([
            ("thread_id", 1), ("type", 1), ("sequence", -1),
        ])

    @staticmethod
    def _item_key(thread_id: str, item_id: str) -> str:
        return f"{len(thread_id)}:{thread_id}:{item_id}"

    @classmethod
    def item_document(cls, thread_id: str, item_id: str, sequence: int,
                      kind: str, body: MongoDocument, at: datetime) -> MongoDocument:
        return {"_id": cls._item_key(thread_id, item_id), "item_id": item_id,
                "thread_id": thread_id, "sequence": sequence, "type": kind,
                "body": body, "created_at": at}

    @classmethod
    def initial_documents(cls, request: ThreadCreate, at: datetime
                          ) -> tuple[MongoDocument, MongoDocument]:
        first = cls.item_document(request.thread_id, f"{request.thread_id}:initial", 1,
                                  "user_message", {"text": request.initial_message}, at)
        thread = {
            "_id": request.thread_id,
            "project_id": request.project_id,
            "owner_id": request.owner_id,
            "task": request.task,
            "branch": request.branch,
            "documents": [doc.model_dump(mode="json") for doc in request.documents],
            "initial_document_ids": [doc.document_id for doc in request.documents],
            "intent_preview": request.initial_message.strip().splitlines()[0][:160],
            "status": request.initial_status,
            "lane": request.lane,
            "revision": 1,
            "next_sequence": 2,
            "pending_item": first,
            "current_draft": None,
            "pending_stage_review": None,
            "accept_operation_id": None,
            "current_attempt_id": None,
            "created_at": at,
            "updated_at": at,
        }
        if request.model_draft is not None:
            thread["model_draft"] = request.model_draft.model_dump(mode="json")
        return thread, first

    @staticmethod
    def attempt_state(attempt: Attempt, work: MongoDocument | None
                      ) -> tuple[MongoDocument, MongoDocument]:
        changes: MongoDocument = {"current_attempt_id": attempt.attempt_id,
                                  "current_draft": None,
                                  "pending_stage_review": None}
        body = attempt.model_dump(mode="json")
        if work is not None:
            changes.update({"work": deepcopy(work), "status": "queued"})
            body["prepared"] = deepcopy(work["prepared"])
        return body, changes

    @staticmethod
    def _scope(thread_id: str, scope: ThreadScope) -> MongoDocument:
        return {"_id": thread_id, "project_id": scope.project_id, "owner_id": scope.owner_id}

    async def get(self, thread_id: str, scope: ThreadScope) -> MongoDocument:
        thread = await self.threads.find_one(self._scope(thread_id, scope))
        if thread is None:
            raise LookupError("thread not found in owner/project scope")
        return cast(MongoDocument, thread)

    async def find_existing_intent(
        self, thread_id: str, scope: ThreadScope, *, task: str, branch: str,
        document_ids: list[str], initial_message: str, lane: str = "interactive",
        model_draft: ModellingDraftRef | None = None,
    ) -> MongoDocument | None:
        """Match immutable create identity even after links or source bytes change."""
        existing = await self.threads.find_one(self._scope(thread_id, scope))
        if existing is None:
            return None
        original_ids = existing.get("initial_document_ids")
        if original_ids is None:
            original_ids = [doc["document_id"] for doc in existing["documents"]]
        if (existing["task"] != task or existing["branch"] != branch
                or existing["lane"] != lane or original_ids != document_ids
                or existing.get("model_draft") != (
                    model_draft.model_dump(mode="json") if model_draft else None
                )):
            raise ThreadConflict("thread ID reused with different creation data", existing)
        initial_id = f"{thread_id}:initial"
        pending = existing.get("pending_item")
        first = pending if pending and pending["item_id"] == initial_id else None
        first = first or await self.items.find_one({
            "thread_id": thread_id, "item_id": initial_id,
        })
        if first is None or first["type"] != "user_message" or first["body"] != {"text": initial_message}:
            raise ThreadConflict("thread ID reused with different initial message", existing)
        await self.recover_item(thread_id, scope)
        return await self.get(thread_id, scope)

    async def create(
        self,
        request: ThreadCreate,
        *,
        continuation: tuple[str, int, MongoDocument] | None = None,
    ) -> MongoDocument:
        if continuation is not None:
            source_id, source_revision, context = continuation
            source = await self.get(source_id, request)
            if (
                request.task != "datamodel"
                or request.initial_status != "queued"
                or source["revision"] != source_revision
                or source["branch"] != request.branch
                or not (source["task"] == request.task == "datamodel"
                        or (source["task"] == "extraction"
                            and context.get("extraction_exception") is not None))
                or context.get("project_id") != request.project_id
                or context.get("owner_id") != request.owner_id
                or context.get("branch") != request.branch
            ):
                raise ThreadConflict(
                    "continuation source changed or differs in scope", source
                )
        thread, _first = self.initial_documents(request, datetime.now(UTC))
        if continuation is not None:
            thread["continuation_source"] = {
                "thread_id": source_id,
                "revision": source_revision,
            }
            thread["continuation_pending"] = context
            check_document_budget(thread, label="continuation")
        try:
            await self.threads.insert_one(thread)
        except DuplicateKeyError:
            existing = await self.get(request.thread_id, request)
            if existing.get("continuation_source") != thread.get(
                "continuation_source"
            ) or (
                continuation is not None
                and existing.get("continuation_pending") not in (None, context)
            ):
                raise ThreadConflict(
                    "thread ID reused with different continuation", existing
                )
            matched = await self.find_existing_intent(
                request.thread_id,
                request,
                task=request.task,
                branch=request.branch,
                document_ids=[doc.document_id for doc in request.documents],
                initial_message=request.initial_message,
                lane=request.lane,
                model_draft=request.model_draft,
            )
            if matched is None:
                raise LookupError("thread not found in owner/project scope")
        await self.recover_item(request.thread_id, request)
        return await self.get(request.thread_id, request)

    async def list_for(
        self, scope: ThreadScope, *, corpus_id: str, after: str = "",
        limit: int = 50, branch: str | None = None,
        task: ReferenceId | None = None,
        document_id: str | None = None, status: Status | None = None,
        q: str | None = None,
    ) -> list[MongoDocument]:
        """Search scoped threads without loading transcripts into application memory."""
        if not 1 <= limit <= 200:
            raise ValueError("thread listing limit must be between 1 and 200")
        query: MongoDocument = scope.model_dump()
        if branch is not None:
            query["branch"] = branch
        if task is not None:
            query["task"] = task
        if document_id is not None:
            query["documents"] = {"$elemMatch": {
                "project_id": scope.project_id,
                "corpus_id": corpus_id,
                "document_id": document_id,
            }}
        if status is not None:
            query["status"] = status
        needle = q.strip() if q is not None else ""
        if len(needle) > 120:
            raise ValueError("thread search is limited to 120 characters")

        def search_stages() -> list[MongoDocument]:
            if not needle:
                return []
            literal = re.escape(needle)
            return [
                {"$lookup": {
                    "from": "thread_items", "let": {"thread_id": "$_id"},
                    "pipeline": [
                        {"$match": {"$expr": {"$eq": ["$thread_id", "$$thread_id"]},
                                    "$or": [
                                        {"type": "user_message", "body.text": {
                                            "$regex": literal, "$options": "i",
                                        }},
                                        {"type": "draft", "body.content.assistant_messages.text": {
                                            "$regex": literal, "$options": "i",
                                        }},
                                    ]}},
                        {"$limit": 1}, {"$project": {"_id": 1}},
                    ], "as": "matching_message",
                }},
                {"$match": {"$or": [
                    {"_id": {"$regex": literal, "$options": "i"}},
                    {"documents.document_id": {"$regex": literal, "$options": "i"}},
                    {"matching_message.0": {"$exists": True}},
                    {"pending_item.type": "user_message",
                     "pending_item.body.text": {"$regex": literal, "$options": "i"}},
                ]}},
                {"$unset": "matching_message"},
            ]

        if after:
            cursor_query = await self.threads.aggregate([
                {"$match": {**query, "_id": after}}, *search_stages(),
                {"$project": {"updated_at": 1}},
            ], maxTimeMS=10000)
            cursor = await cursor_query.to_list(1)
            if not cursor:
                raise LookupError("thread cursor not found in this listing scope")
            query["$or"] = [
                {"updated_at": {"$lt": cursor[0]["updated_at"]}},
                {"updated_at": cursor[0]["updated_at"], "_id": {"$lt": after}},
            ]
        pipeline: list[MongoDocument] = [
            {"$match": query},
            {"$sort": {"updated_at": -1, "_id": -1}},
            *search_stages(), {"$limit": limit},
            {"$lookup": {
                "from": "thread_items", "let": {"thread_id": "$_id"},
                "pipeline": [
                    {"$match": {"$expr": {"$eq": ["$thread_id", "$$thread_id"]},
                                "type": "user_message"}},
                    {"$sort": {"sequence": -1}}, {"$limit": 1},
                    {"$project": {"body.text": 1, "sequence": 1}},
                ], "as": "latest_message",
            }},
        ]
        listing = await self.threads.aggregate(pipeline, maxTimeMS=10000)
        rows = await listing.to_list(limit)
        for row in rows:
            latest = row.pop("latest_message", [])
            message = latest[0] if latest else None
            pending = row.get("pending_item")
            if pending and pending.get("type") == "user_message" and (
                message is None or pending["sequence"] > message["sequence"]
            ):
                message = pending
            row["message_preview"] = (
                message["body"]["text"].strip().replace("\n", " ")[:160]
                if message else ""
            )
        return cast(list[MongoDocument], rows)

    async def recover_item(self, thread_id: str, scope: ThreadScope) -> None:
        """Finish a reserved item. The reservation and thread state share one atomic write."""
        thread = await self.get(thread_id, scope)
        item = thread.get("pending_item")
        if item is None:
            return
        try:
            await self.items.insert_one(item)
        except DuplicateKeyError:
            existing = await self.items.find_one({"_id": item["_id"]})
            if existing is None or {
                key: value for key, value in existing.items() if key != "created_at"
            } != {key: value for key, value in item.items() if key != "created_at"}:
                raise ThreadConflict("audit item identity collision", thread)
        await self.threads.update_one(
            {**self._scope(thread_id, scope), "pending_item._id": item["_id"]},
            {"$set": {"pending_item": None}},
        )

    async def _record(
        self, thread_id: str, scope: ThreadScope, *, item_id: str, kind: str,
        body: MongoDocument, expected_revision: int,
        changes: MongoDocument | None = None,
        required: MongoDocument | None = None,
    ) -> MongoDocument:
        query = {**self._scope(thread_id, scope), "revision": expected_revision,
                 "pending_item": None, **(required or {})}
        thread = await self.get(thread_id, scope)
        if thread.get("pending_item"):
            await self.recover_item(thread_id, scope)
            thread = await self.get(thread_id, scope)
        if thread["revision"] != expected_revision:
            raise ThreadRevisionConflict("stale thread revision", thread)
        if await self.items.find_one({"thread_id": thread_id, "item_id": item_id}):
            raise ThreadConflict("item ID already exists in this thread", thread)
        sequence = thread["next_sequence"]
        item = self.item_document(thread_id, item_id, sequence, kind, body, datetime.now(UTC))
        update = {"$set": {"pending_item": item, "updated_at": item["created_at"],
                           **(changes or {})},
                  "$inc": {"revision": 1, "next_sequence": 1}}
        projected = dict(thread)
        for key, value in update["$set"].items():
            if "." not in key:
                projected[key] = value
        check_document_budget(projected)
        result = await self.threads.find_one_and_update(
            query, update, return_document=ReturnDocument.AFTER
        )
        if result is None:
            raise ThreadRevisionConflict(
                "thread changed during item reservation", await self.get(thread_id, scope)
            )
        await self.recover_item(thread_id, scope)
        return item

    async def add_message(
        self, thread_id: str, scope: ThreadScope, text: str, expected_revision: int,
        *, item_id: str | None = None, notes_only: bool = False,
    ) -> MongoDocument:
        if not text.strip():
            raise ValueError("message must contain text")
        await self.get(thread_id, scope)
        message_id = item_id or str(uuid4())
        existing = await self.items.find_one({"thread_id": thread_id, "item_id": message_id})
        if existing is not None:
            if existing["type"] == "user_message" and existing["body"] == {"text": text}:
                return cast(MongoDocument, existing)
            raise ThreadConflict("message ID reused with different content", await self.get(thread_id, scope))
        try:
            return await self._record(
                thread_id, scope, item_id=message_id, kind="user_message",
                body={"text": text}, expected_revision=expected_revision,
                required={"accept_operation_id": None,
                          "status": {"$in": ["needs_input", "needs_review", "failed"]}
                          if notes_only else {"$nin": ["accepted", "discarded", "cancelled"]}},
            )
        except ThreadConflict:
            existing = await self.items.find_one({"thread_id": thread_id, "item_id": message_id})
            if existing is not None and existing["type"] == "user_message" and existing["body"] == {"text": text}:
                return cast(MongoDocument, existing)
            raise

    async def replace_documents(
        self, thread_id: str, scope: ThreadScope,
        documents: tuple[DocumentRef, ...], expected_revision: int,
    ) -> MongoDocument:
        thread = await self.get(thread_id, scope)
        if (not documents and thread["task"] != "datamodel") or len(documents) > 20:
            raise ValueError("thread requires an allowed number of linked documents")
        if any(doc.project_id != scope.project_id for doc in documents):
            raise ValueError("linked document belongs to another project")
        if len({doc.document_id for doc in documents}) != len(documents):
            raise ValueError("duplicate linked document ID")
        serialized = [doc.model_dump(mode="json") for doc in documents]
        if thread.get("current_draft") and thread.get("work"):
            targets = await self._attempt_documents(thread, scope)
            if any(doc not in serialized for doc in targets):
                resolved_modelling = (
                    thread["task"] == "datamodel"
                    and thread["status"] == "needs_input"
                    and await self.items.find_one({
                        "thread_id": thread_id,
                        "type": {"$in": ["model_review", "cq_review", "artifact_review"]},
                        "body.draft_item_id": thread["current_draft"]["item_id"],
                        "body.draft_revision": thread["current_draft"]["revision"],
                    }) is not None
                )
                if not resolved_modelling:
                    raise ThreadConflict(
                        "resolve the current draft before changing its source references", thread
                    )
        await self._record(
            thread_id, scope, item_id=str(uuid4()), kind="documents",
            body={"documents": serialized}, expected_revision=expected_revision,
            changes={"documents": serialized},
            required={"status": {"$in": ["needs_input", "needs_review", "failed"]},
                      "accept_operation_id": None},
        )
        return await self.get(thread_id, scope)

    async def _attempt_documents(
        self, thread: MongoDocument, scope: ThreadScope,
    ) -> list[MongoDocument]:
        """The attempt audit owns pinned references; storage need not load the engine."""
        await self.recover_item(thread["_id"], scope)
        attempt = await self.items.find_one({
            "thread_id": thread["_id"], "item_id": thread["current_attempt_id"], "type": "attempt",
        })
        if attempt is None:
            raise ThreadConflict("frozen attempt audit is missing", thread)
        return cast(list[MongoDocument], attempt["body"]["documents"])

    async def add_attempt(
        self, thread_id: str, scope: ThreadScope, attempt: Attempt,
        expected_revision: int, *, work: MongoDocument | None = None,
    ) -> MongoDocument:
        thread = await self.get(thread_id, scope)
        linked = thread["documents"]
        pinned_targets = await self._attempt_documents(thread, scope) if thread.get("work") else []
        if any(doc.model_dump(mode="json") not in linked
               and doc.model_dump(mode="json") not in pinned_targets
               for doc in attempt.documents):
            raise ValueError("attempt references a document outside the thread")
        for item_id in attempt.intent_item_ids:
            item = await self.items.find_one({"item_id": item_id, "thread_id": thread_id,
                                              "type": "user_message"})
            if item is None:
                raise ValueError("attempt intent must reference an existing user message")
        body, changes = self.attempt_state(attempt, work)
        required: MongoDocument = {"accept_operation_id": None,
            "pending_stage_review": None,
            "status": {"$nin": ["accepted", "discarded", "cancelled", "running"]}}
        return await self._record(
            thread_id, scope, item_id=attempt.attempt_id, kind="attempt",
            body=body,
            expected_revision=expected_revision, changes=changes, required=required,
        )

    async def add_draft(
        self, thread_id: str, scope: ThreadScope, draft: Draft,
        expected_revision: int, *, item_id: str | None = None,
        completion_token: str | None = None,
        completion_status: Literal["needs_review", "needs_input"] = "needs_review",
        review_status: Literal["needs_review", "needs_input"] | None = None,
    ) -> MongoDocument:
        attempt = await self.items.find_one({"item_id": draft.attempt_id,
                                             "thread_id": thread_id, "type": "attempt"})
        if attempt is None:
            raise ValueError("draft references an unknown attempt")
        thread = await self.get(thread_id, scope)
        if thread.get("current_attempt_id") != draft.attempt_id:
            raise ValueError("draft must belong to the current attempt")
        previous = thread.get("current_draft")
        if previous and draft.revision != previous["revision"] + 1:
            raise ValueError("draft revision must advance by one")
        if not previous and draft.revision != 1:
            raise ValueError("first draft revision must be one")
        draft_item_id = item_id or str(uuid4())
        changes: MongoDocument = {"current_draft": {"item_id": draft_item_id, "revision": draft.revision}}
        required: MongoDocument = {"accept_operation_id": None, "current_attempt_id": draft.attempt_id,
                                  "status": {"$nin": ["accepted", "discarded", "cancelled"]}}
        if completion_token is not None:
            changes.update({"status": completion_status, "work.token": None})
            required.update({"status": "running", "work.token": completion_token})
        elif review_status is not None:
            changes.update({"status": review_status})
            required.update({"status": {"$in": ["needs_review", "needs_input", "queued"]}})
        return await self._record(
            thread_id, scope, item_id=draft_item_id, kind="draft",
            body=deepcopy(draft.model_dump(mode="json")), expected_revision=expected_revision,
            changes=changes, required=required,
        )

    async def transition(
        self, thread_id: str, scope: ThreadScope, target: Status,
        expected_revision: int, *, reason: str | None = None,
    ) -> MongoDocument:
        thread = await self.get(thread_id, scope)
        transition_status(thread["status"], target)
        if target == "cancelled" and not reason:
            raise ValueError("cancellation requires a reason")
        if target == "queued" and thread.get("pending_stage_review") is not None:
            raise ThreadConflict("decide the pending stage review before resuming", thread)
        changes: MongoDocument = {"status": target}
        if target in {"cancelled", "discarded"}:
            changes["pending_stage_review"] = None
        return await self._record(
            thread_id, scope, item_id=str(uuid4()), kind="status",
            body={"from": thread["status"], "to": target, "reason": reason},
            expected_revision=expected_revision, changes=changes,
            required={"status": thread["status"], "accept_operation_id": None,
                      **({"pending_stage_review": None} if target == "queued" else {})},
        )

    async def items_for(
        self, thread_id: str, scope: ThreadScope, *,
        after_sequence: int = 0, limit: int = 200,
        item_type: Literal["cq_decision"] | None = None,
    ) -> list[MongoDocument]:
        await self.recover_item(thread_id, scope)
        if after_sequence < 0 or not 1 <= limit <= 1000:
            raise ValueError("invalid item page")
        query: MongoDocument = {"thread_id": thread_id,
                                "sequence": {"$gt": after_sequence}}
        if item_type is not None:
            query["type"] = item_type
        return cast(list[MongoDocument], await self.items.find(query)
                    .sort("sequence", 1).limit(limit).to_list(limit))

    async def select_legacy_draft(
        self, scope: ThreadScope, document: DocumentRef, *, task: str, branch: str,
    ) -> MongoDocument:
        """A legacy document/version request must resolve exactly one reviewable draft."""
        matches = await self.threads.find({
            "project_id": scope.project_id, "owner_id": scope.owner_id,
            "task": task, "branch": branch,
            "documents": document.model_dump(mode="json"),
            "status": "needs_review", "current_draft": {"$ne": None},
        }).limit(2).to_list(2)
        if len(matches) != 1:
            raise ThreadConflict(
                "legacy review needs one eligible draft; use an explicit thread/draft identity",
                {"matching_threads": [match["_id"] for match in matches]},
            )
        return cast(MongoDocument, matches[0])
