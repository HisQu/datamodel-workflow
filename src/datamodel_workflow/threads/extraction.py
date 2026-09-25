"""Queue and human review of one server-prepared extraction draft."""

from __future__ import annotations

from typing import Literal
from uuid import uuid4

from ..extraction.prepared import PreparedExtractionRun
from .models import ThreadScope, may_reselect_after_connection_failure
from .prepared import make_attempt, prepared_payload, prepared_run
from .repository import MongoDocument, ThreadConflict
from .service import ThreadService


async def extraction_intent(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    expected_revision: int, document_id: str, intent_item_id: str,
) -> tuple[MongoDocument, str]:
    """Select a saved message and one linked source for a first draft pilot."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if thread["revision"] != expected_revision:
        raise ThreadConflict("stale thread revision", thread)
    if thread["task"] != "extraction" or thread["status"] != "needs_input":
        raise ThreadConflict("this thread cannot start a new extraction pilot", thread)
    if document_id not in {doc["document_id"] for doc in thread["documents"]}:
        raise ValueError("select a document linked to this thread")
    message = await repository.items.find_one({
        "thread_id": thread_id, "item_id": intent_item_id, "type": "user_message",
    })
    if message is None:
        raise ValueError("select a saved message from this thread")
    if thread.get("work"):
        current = thread.get("current_draft")
        if current is None:
            if not may_reselect_after_connection_failure(thread):
                raise ThreadConflict("retry the frozen attempt before starting a correction", thread)
            return thread, str(message["body"]["text"])
        review = await repository.items.find_one({
            "thread_id": thread_id, "type": "extraction_review",
            "body.draft_item_id": current["item_id"],
            "body.draft_revision": current["revision"],
            "body.decision": "changes_requested",
        })
        if review is None:
            raise ThreadConflict("request changes to the current draft before a new pilot", thread)
        if message["sequence"] <= review["sequence"]:
            raise ValueError("save a new instruction after requesting changes")
    return thread, str(message["body"]["text"])


async def enqueue_extraction(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    prepared: PreparedExtractionRun, expected_revision: int, intent_item_id: str,
) -> MongoDocument:
    """Persist exact candidate, source and provider choice in the existing queue."""
    thread = await service.repository.get(thread_id, scope)
    if prepared.source.document.model_dump(mode="json") not in thread["documents"]:
        raise ThreadConflict("source changed since the thread linked it", thread)
    await service.queue.enqueue(
        thread_id, scope, make_attempt(prepared, (intent_item_id,)),
        prepared_payload(prepared), expected_revision, policy=service.policy,
    )
    return await service.repository.get(thread_id, scope)


async def review_extraction(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    expected_revision: int, draft_item_id: str, draft_revision: int,
    decision: Literal["reviewed", "changes_requested"],
) -> MongoDocument:
    """Record an owner interpretation of a draft; never grant release authority."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    current = {"item_id": draft_item_id, "revision": draft_revision}
    if (thread["task"] != "extraction" or thread.get("current_draft") != current
            or thread["status"] not in {"needs_input", "needs_review"}):
        raise ThreadConflict("review must select the current extraction draft", thread)
    item = await repository.items.find_one({
        "thread_id": thread_id, "item_id": draft_item_id, "type": "draft",
    })
    if item is None:
        raise ThreadConflict("draft audit is incomplete", thread)
    if await repository.items.find_one({
        "thread_id": thread_id, "type": "extraction_review",
        "body.draft_item_id": draft_item_id,
    }):
        raise ThreadConflict("this draft already has a review decision", thread)
    content = item["body"]["content"]
    prepared = prepared_run(thread["work"]["prepared"])
    if (not isinstance(prepared, PreparedExtractionRun)
            or content.get("kind") != "extraction"
            or item["body"]["attempt_id"] != thread["current_attempt_id"]
            or content.get("candidate_sha256") != prepared.candidate.candidate_sha256
            or content.get("run_input_sha256") != prepared.input_sha256):
        raise ThreadConflict("draft identities differ from the current prepared run", thread)
    if decision == "reviewed" and content.get("report", {}).get("valid") is not True:
        raise ThreadConflict("resolve the technical validation failures before review", thread)
    await repository._record(
        thread_id, scope, item_id=uuid4().hex, kind="extraction_review",
        body={
            "draft_item_id": draft_item_id, "draft_revision": draft_revision,
            "decision": decision, "candidate_sha256": content["candidate_sha256"],
            "run_input_sha256": content["run_input_sha256"],
            "reviewer_id": scope.owner_id, "authority": "draft",
            "release_authorized": False,
        },
        expected_revision=expected_revision,
        changes={"status": "accepted" if decision == "reviewed" else "needs_input"},
        required={"current_draft": current, "status": thread["status"],
                  "task": "extraction", "accept_operation_id": None},
    )
    return await repository.get(thread_id, scope)
