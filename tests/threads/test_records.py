"""Stored envelopes fail closed before scheduler or command side effects."""

from copy import deepcopy
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from datamodel_workflow.errors import IntegrityViolation
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.models import ThreadCreate, ThreadScope
from datamodel_workflow.threads.queue import ThreadQueue, queued_work
from datamodel_workflow.threads.records import stored_item, stored_thread
from datamodel_workflow.threads.repository import ThreadRepository
from tests.support.threads import sample_refs
from tests.support.annotation import prepared_annotation
from datamodel_workflow.threads.prepared import make_attempt

pytest_plugins = ("tests.support.mongo",)


def initial():
    document, _second, _scope, _snapshot = sample_refs()
    return ThreadRepository.initial_documents(ThreadCreate(
        thread_id="record", project_id="rg", owner_id="alice", task="annotation",
        branch="main", documents=(document,), initial_message="Annotate the source.",
    ), datetime(2026, 9, 30, tzinfo=UTC))


def test_valid_envelopes_use_attributes_and_preserve_private_storage_extensions():
    raw, item = initial()
    raw["private_owner_metadata"] = {"credential": "private fixture"}
    thread = stored_thread(raw)
    assert thread.thread_id == "record"
    assert thread.pending_item.item_id == item["item_id"]
    assert thread.storage_document()["private_owner_metadata"] == raw["private_owner_metadata"]
    with pytest.raises(TypeError):
        thread["revision"]


def test_historical_missing_time_stays_unknown_but_new_writes_require_recorded_time():
    _raw, item = initial()
    item.pop("created_at")
    historical = stored_item(item)
    assert historical.created_at is None
    assert "created_at" not in historical.storage_document()
    with pytest.raises(IntegrityViolation):
        ThreadRepository.item_document("record", "new", 2, "user_message",
                                       {"text": "New instruction."}, None)


@pytest.mark.parametrize("changes", [
    {"status": "unknown"}, {"task": "unknown"}, {"lane": "unknown"},
    {"status": "running"}, {"current_draft": {"item_id": "draft", "revision": "1"}},
    {"work": {"prepared": {}, "ready": "true"}},
])
def test_corrupt_stored_state_is_integrity_failure(changes):
    raw, _item = initial()
    raw.update(changes)
    with pytest.raises(IntegrityViolation) as failure:
        stored_thread(raw)
    assert failure.value.code == "integrity_violation"


@pytest.mark.parametrize("change", ["thread", "sequence", "type", "body"])
def test_pending_item_cannot_escape_or_corrupt_its_reservation(change):
    raw, _item = initial()
    pending = raw["pending_item"]
    if change == "thread":
        pending["thread_id"] = "other"
    elif change == "sequence":
        pending["sequence"] = raw["next_sequence"]
    elif change == "type":
        pending["type"] = "unknown"
    else:
        pending["body"] = {"text": 42}
    with pytest.raises(IntegrityViolation):
        stored_thread(raw)


def test_work_datetimes_and_claim_are_validated_without_reinterpreting_frozen_payload():
    raw, _item = initial()
    at = raw["created_at"]
    raw.update(status="running", current_attempt_id="attempt", work=queued_work(
        {"kind": "datamodel", "archived_payload": {"private": "unchanged"}},
        WorkerPolicy(), at,
    ))
    raw["work"]["token"] = "claim"
    record = stored_thread(raw)
    assert record.require_work().not_before == at
    assert record.require_work().deadline > at
    assert record.require_claim_token() == "claim"
    assert record.require_work().prepared == raw["work"]["prepared"]
    for field in ("not_before", "deadline"):
        corrupt = deepcopy(raw)
        corrupt["work"][field] = "2026-09-30T00:00:00Z"
        with pytest.raises(IntegrityViolation):
            stored_thread(corrupt)


@pytest.mark.parametrize("kind,body", [
    ("attempt", {"attempt_id": "attempt"}),
    ("draft", {"attempt_id": "attempt", "revision": "1", "content": {}}),
])
def test_existing_body_models_validate_selected_item_kinds(kind, body):
    _raw, item = initial()
    item.update(type=kind, body=body)
    with pytest.raises(IntegrityViolation):
        stored_item(item)


def test_attempt_envelope_retains_historical_extension_facts_but_validates_known_fields():
    _raw, item = initial()
    body = make_attempt(prepared_annotation(), ("record:initial",)).model_dump(mode="json")
    body["private_historical_metadata"] = {"recorded": "opaque factual value"}
    item.update(type="attempt", body=body)
    assert stored_item(item).body == body
    assert stored_item(item).storage_document()["body"] == body
    body["attempt_id"] = 42
    with pytest.raises(IntegrityViolation):
        stored_item(item)


@pytest.mark.asyncio
async def test_corrupt_queued_work_is_rejected_before_claim_write():
    raw, _item = initial()
    raw["work"] = queued_work({"kind": "unknown"}, WorkerPolicy(), raw["created_at"])
    database = {
        "threads": SimpleNamespace(find_one=AsyncMock(return_value=raw),
                                   find_one_and_update=AsyncMock()),
        "thread_items": SimpleNamespace(),
    }
    repository = ThreadRepository(database)
    with pytest.raises(IntegrityViolation):
        await ThreadQueue(repository).claim()
    database["threads"].find_one_and_update.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_command_projection_is_rejected_before_cas_write():
    raw, _item = initial()
    raw["pending_item"] = None
    database = {
        "threads": SimpleNamespace(find_one=AsyncMock(return_value=raw),
                                   find_one_and_update=AsyncMock()),
        "thread_items": SimpleNamespace(find_one=AsyncMock(return_value=None)),
    }
    repository = ThreadRepository(database)
    with pytest.raises(IntegrityViolation):
        await repository._record("record", ThreadScope(project_id="rg", owner_id="alice"),
            item_id="invalid", kind="status", body={"to": "running"},
            expected_revision=1, changes={"status": "running"})
    database["threads"].find_one_and_update.assert_not_awaited()


@pytest.mark.asyncio
async def test_unknown_workflow_is_rejected_before_thread_insert():
    raw, _item = initial()
    database = {"threads": SimpleNamespace(insert_one=AsyncMock()),
                "thread_items": SimpleNamespace()}
    repository = ThreadRepository(database)
    with pytest.raises(IntegrityViolation):
        await repository.create(ThreadCreate(
            thread_id="unknown", project_id="rg", owner_id="alice", task="unknown",
            branch="main", documents=stored_thread(raw).documents,
            initial_message="Prepare this source.",
        ))
    database["threads"].insert_one.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_repository_reads_and_scoped_selectors_keep_exact_audit_identity(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    raw, first = initial()
    raw["pending_item"] = None
    await repository.threads.insert_one(raw)
    await repository.items.insert_one(first)
    thread = await repository.get("record", ThreadScope(project_id="rg", owner_id="alice"))
    at = raw["created_at"]
    bodies = [
        ("stage_checkpoint", {"run_id": "attempt", "ordinal": 0}),
        ("stage_checkpoint", {"run_id": "other-attempt", "ordinal": 0}),
        ("stage_checkpoint", {"run_id": "attempt", "ordinal": 1}),
        ("model_review", {"draft_item_id": "draft", "draft_revision": 1,
                          "reviewer_id": "alice", "decision": "reviewed"}),
        ("model_review", {"draft_item_id": "draft", "draft_revision": 2,
                          "reviewer_id": "alice", "decision": "reviewed"}),
        ("model_review", {"draft_item_id": "draft", "draft_revision": 1,
                          "reviewer_id": "bob", "decision": "reviewed"}),
    ]
    for sequence, (kind, body) in enumerate(bodies, start=2):
        await repository.items.insert_one(repository.item_document(
            "record", f"item-{sequence}", sequence, kind, body, at))
    await repository.items.insert_one(repository.item_document(
        "other-thread", "private-item", 1, "stage_checkpoint",
        {"run_id": "attempt", "ordinal": 0}, at))
    assert [row.item_id for row in await repository.checkpoint_items(
        thread, "attempt", through_ordinal=0)] == ["item-2"]
    assert [row.item_id for row in await repository.checkpoint_items(
        thread, "attempt")] == ["item-2", "item-4"]
    assert [row.item_id for row in await repository.saved_artifact_items(
        thread, after_sequence=2, limit=1)] == ["item-3", "item-4"]
    review = await repository.reviewed_model_item(
        thread, draft_item_id="draft", draft_revision=1, reviewer_id="alice")
    assert review.item_id == "item-5"
    assert (await repository.review_decision_item(thread, "draft", "model_review")).item_id == "item-5"
    assert await repository.review_decision_item(thread, "draft", "cq_review") is None
    assert await repository.review_decision_item(thread, "other-draft", "model_review") is None
    await repository.items.insert_one(repository.item_document(
        "other-thread", "private-review", 2, "extraction_review",
        {"draft_item_id": "draft"}, at))
    await repository.items.insert_one(repository.item_document(
        "record", "same-type-other-draft", 8, "extraction_review",
        {"draft_item_id": "other-draft"}, at))
    assert await repository.extraction_review_item(thread, "draft") is None
    await repository.items.insert_one(repository.item_document(
        "record", "exact-review", 9, "extraction_review",
        {"draft_item_id": "draft"}, at))
    assert (await repository.extraction_review_item(thread, "draft")).item_id == "exact-review"
    assert await repository.item_for(thread, "private-item") is None
    assert (await repository.items_for("record", thread))[0].item_id == first["item_id"]
    assert (await repository.list_for(thread, corpus_id="rg"))[0].thread_id == "record"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_corrupt_database_reads_are_integrity_failures(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    raw, first = initial()
    raw["pending_item"] = None
    await repository.threads.insert_one(raw)
    await repository.items.insert_one(first)
    scope = ThreadScope(project_id="rg", owner_id="alice")
    thread = await repository.get("record", scope)
    await repository.items.update_one({"item_id": first["item_id"]},
                                     {"$set": {"body.text": 42}})
    with pytest.raises(IntegrityViolation):
        await repository.item_for(thread, first["item_id"])
    with pytest.raises(IntegrityViolation):
        await repository.items_for("record", scope)
    await repository.threads.update_one({"_id": "record"}, {"$set": {"status": "unknown"}})
    with pytest.raises(IntegrityViolation):
        await repository.get("record", scope)
    with pytest.raises(IntegrityViolation):
        await repository.list_for(scope, corpus_id="rg")
