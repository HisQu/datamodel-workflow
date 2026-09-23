"""Scoped thread documents and replayable append-only items on standalone Mongo."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Literal, cast
from uuid import uuid4

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..text_references import DocumentRef
from .models import Attempt, Draft, ThreadCreate, ThreadScope, Status, transition_status

MongoDocument = dict[str, Any]


class ThreadConflict(RuntimeError):
    def __init__(self, reason: str, current: MongoDocument | None = None) -> None:
        super().__init__(reason)
        self.current = current


class ThreadRepository:
    def __init__(self, database: Any) -> None:
        self.threads: Any = database["threads"]
        self.items: Any = database["thread_items"]

    async def ensure_indexes(self) -> None:
        await self.threads.create_index(
            [("owner_id", 1), ("project_id", 1), ("status", 1), ("updated_at", -1)]
        )
        await self.threads.create_index([("project_id", 1), ("documents.document_id", 1)])
        await self.items.create_index([("thread_id", 1), ("sequence", 1)], unique=True)
        await self.items.create_index([("thread_id", 1), ("item_id", 1)], unique=True)
        await self.items.create_index([("thread_id", 1), ("type", 1)])

    @staticmethod
    def _item_key(thread_id: str, item_id: str) -> str:
        return f"{len(thread_id)}:{thread_id}:{item_id}"

    @staticmethod
    def _scope(thread_id: str, scope: ThreadScope) -> MongoDocument:
        return {"_id": thread_id, "project_id": scope.project_id, "owner_id": scope.owner_id}

    async def get(self, thread_id: str, scope: ThreadScope) -> MongoDocument:
        thread = await self.threads.find_one(self._scope(thread_id, scope))
        if thread is None:
            raise LookupError("thread not found in owner/project scope")
        return cast(MongoDocument, thread)

    async def create(self, request: ThreadCreate) -> MongoDocument:
        now = datetime.now(timezone.utc)
        first = {
            "_id": self._item_key(request.thread_id, f"{request.thread_id}:initial"),
            "item_id": f"{request.thread_id}:initial",
            "thread_id": request.thread_id, "sequence": 1, "type": "user_message",
            "body": {"text": request.initial_message}, "created_at": now,
        }
        thread = {
            "_id": request.thread_id, "project_id": request.project_id,
            "owner_id": request.owner_id, "task": request.task, "branch": request.branch,
            "documents": [doc.model_dump(mode="json") for doc in request.documents],
            "status": "queued", "lane": request.lane, "revision": 1,
            "next_sequence": 2, "pending_item": first, "current_draft": None,
            "accept_operation_id": None, "current_attempt_id": None,
            "created_at": now, "updated_at": now,
        }
        try:
            await self.threads.insert_one(thread)
        except DuplicateKeyError:
            existing = await self.get(request.thread_id, request)
            expected = {key: thread[key] for key in (
                "project_id", "owner_id", "task", "branch", "documents", "lane",
            )}
            if any(existing.get(key) != value for key, value in expected.items()):
                raise ThreadConflict("thread ID reused with different creation data", existing)
            pending = existing.get("pending_item")
            initial = pending if pending and pending["_id"] == first["_id"] else None
            initial = initial or await self.items.find_one({
                "thread_id": request.thread_id, "item_id": first["item_id"],
            })
            if initial is None or initial["body"] != first["body"]:
                raise ThreadConflict("thread ID reused with different initial message", existing)
        await self.recover_item(request.thread_id, request)
        return await self.get(request.thread_id, request)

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
            raise ThreadConflict("stale thread revision", thread)
        if await self.items.find_one({"thread_id": thread_id, "item_id": item_id}):
            raise ThreadConflict("item ID already exists in this thread", thread)
        sequence = thread["next_sequence"]
        item = {
            "_id": self._item_key(thread_id, item_id),
            "item_id": item_id, "thread_id": thread_id,
            "sequence": sequence, "type": kind, "body": body,
            "created_at": datetime.now(timezone.utc),
        }
        update = {"$set": {"pending_item": item, "updated_at": item["created_at"],
                           **(changes or {})},
                  "$inc": {"revision": 1, "next_sequence": 1}}
        result = await self.threads.find_one_and_update(
            query, update, return_document=ReturnDocument.AFTER
        )
        if result is None:
            raise ThreadConflict("thread changed during item reservation", await self.get(thread_id, scope))
        await self.recover_item(thread_id, scope)
        return item

    async def add_message(
        self, thread_id: str, scope: ThreadScope, text: str, expected_revision: int,
        *, item_id: str | None = None,
    ) -> MongoDocument:
        if not text.strip():
            raise ValueError("message must contain text")
        return await self._record(
            thread_id, scope, item_id=item_id or str(uuid4()), kind="user_message",
            body={"text": text}, expected_revision=expected_revision,
            required={"accept_operation_id": None, "status": {"$nin": ["accepted", "discarded", "cancelled"]}},
        )

    async def add_attempt(
        self, thread_id: str, scope: ThreadScope, attempt: Attempt,
        expected_revision: int, *, work: MongoDocument | None = None,
    ) -> MongoDocument:
        thread = await self.get(thread_id, scope)
        if any(doc.model_dump(mode="json") not in thread["documents"] for doc in attempt.documents):
            raise ValueError("attempt references a document outside the thread")
        for item_id in attempt.intent_item_ids:
            item = await self.items.find_one({"item_id": item_id, "thread_id": thread_id,
                                              "type": "user_message"})
            if item is None:
                raise ValueError("attempt intent must reference an existing user message")
        changes: MongoDocument = {"current_attempt_id": attempt.attempt_id, "current_draft": None}
        required: MongoDocument = {"accept_operation_id": None,
            "status": {"$nin": ["accepted", "discarded", "cancelled", "running"]}}
        if work is not None:
            changes.update({"work": deepcopy(work), "status": "queued"})
        return await self._record(
            thread_id, scope, item_id=attempt.attempt_id, kind="attempt",
            body={**attempt.model_dump(mode="json"), **({"prepared": deepcopy(work["prepared"])} if work else {})},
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
        return await self._record(
            thread_id, scope, item_id=str(uuid4()), kind="status",
            body={"from": thread["status"], "to": target, "reason": reason},
            expected_revision=expected_revision, changes={"status": target},
            required={"status": thread["status"], "accept_operation_id": None},
        )

    async def items_for(
        self, thread_id: str, scope: ThreadScope, *,
        after_sequence: int = 0, limit: int = 200,
    ) -> list[MongoDocument]:
        await self.recover_item(thread_id, scope)
        if after_sequence < 0 or not 1 <= limit <= 1000:
            raise ValueError("invalid item page")
        return cast(list[MongoDocument], await self.items.find(
            {"thread_id": thread_id, "sequence": {"$gt": after_sequence}}
        ).sort("sequence", 1).limit(limit).to_list(limit))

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
