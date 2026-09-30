"""Queue and human review of one server-prepared extraction draft."""

from __future__ import annotations

from ..errors import InvalidRequest

from typing import Literal
from uuid import uuid4

from ..extraction.prepared import PreparedExtractionRun
from .models import ThreadScope
from .prepared import make_attempt, prepared_payload, prepared_run
from .records import ThreadRecord, may_reselect_after_connection_failure
from .repository import ThreadRevisionConflict
from .repository import ThreadConflict
from .service import ThreadService


async def extraction_intent(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    expected_revision: int, document_id: str, intent_item_id: str,
) -> tuple[ThreadRecord, str]:
    """Select a saved message and one linked source for a first draft pilot."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    if thread.revision != expected_revision:
        raise ThreadRevisionConflict("stale thread revision", thread)
    if thread.task != "extraction" or thread.status != "needs_input":
        raise ThreadConflict("this thread cannot start a new extraction pilot", thread)
    if document_id not in {doc.document_id for doc in thread.documents}:
        raise InvalidRequest("select a document linked to this thread")
    message = await repository.item_for(thread, intent_item_id)
    if message is None or message.type != "user_message":
        raise InvalidRequest("select a saved message from this thread")
    if thread.work:
        current = thread.current_draft
        if current is None:
            if not may_reselect_after_connection_failure(thread):
                raise ThreadConflict("retry the frozen attempt before starting a correction", thread)
            return thread, str(message.body["text"])
        review = await repository.extraction_review_item(thread, current.item_id)
        if (review is None or review.body.get("draft_revision") != current.revision
                or review.body.get("decision") != "changes_requested"):
            raise ThreadConflict("request changes to the current draft before a new pilot", thread)
        if message.sequence <= review.sequence:
            raise InvalidRequest("save a new instruction after requesting changes")
    return thread, str(message.body["text"])


async def enqueue_extraction(
    service: ThreadService, thread_id: str, scope: ThreadScope, *,
    prepared: PreparedExtractionRun, expected_revision: int, intent_item_id: str,
) -> ThreadRecord:
    """Persist exact candidate, source and provider choice in the existing queue."""
    thread = await service.repository.get(thread_id, scope)
    if prepared.source.document not in thread.documents:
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
) -> ThreadRecord:
    """Record an owner interpretation of a draft; never grant release authority."""
    repository = service.repository
    await repository.recover_item(thread_id, scope)
    thread = await repository.get(thread_id, scope)
    current = {"item_id": draft_item_id, "revision": draft_revision}
    if (thread.task != "extraction" or not thread.is_current_draft(draft_item_id, draft_revision)
            or thread.status not in {"needs_input", "needs_review"}):
        raise ThreadConflict("review must select the current extraction draft", thread)
    item = await repository.item_for(thread, draft_item_id)
    if item is None or item.type != "draft":
        raise ThreadConflict("draft audit is incomplete", thread)
    if await repository.extraction_review_item(thread, draft_item_id) is not None:
        raise ThreadConflict("this draft already has a review decision", thread)
    content = item.body["content"]
    prepared = prepared_run(thread.require_work().prepared)
    if (not isinstance(prepared, PreparedExtractionRun)
            or content.get("kind") != "extraction"
            or item.body["attempt_id"] != thread.current_attempt_id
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
        required={"current_draft": current, "status": thread.status,
                  "task": "extraction", "accept_operation_id": None},
    )
    return await repository.get(thread_id, scope)
