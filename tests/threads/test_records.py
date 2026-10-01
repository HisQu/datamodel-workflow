"""Stored envelopes fail closed before scheduler or command side effects."""

from datamodel_workflow.threads.repository import AuditItem
from copy import deepcopy
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.queue import ThreadQueue, queued_work
from datamodel_workflow.threads.records import stored_item, stored_thread
from datamodel_workflow.threads.repository import ThreadRepository
from tests.support.threads import sample_refs
from tests.support.annotation import prepared_annotation
from datamodel_workflow.threads.prepared import make_attempt

pytest_plugins = ("tests.support.mongo",)


def initial():
    document, _second, _scope, _snapshot = sample_refs()
    return ThreadRepository.initial_documents(
        ThreadCreate(
            thread_id="record",
            project_id="rg",
            owner_id="alice",
            task="annotation",
            branch="main",
            documents=(document,),
            initial_message="Annotate the source.",
        ),
        datetime(2026, 9, 30, tzinfo=UTC),
    )


def test_valid_envelopes_use_attributes_and_preserve_private_storage_extensions():
    raw, item = initial()
    raw["private_owner_metadata"] = {"credential": "private fixture"}
    thread = stored_thread(raw)
    assert thread.thread_id == "record"
    assert thread.pending_item.item_id == item["item_id"]
    assert (
        thread.storage_document()["private_owner_metadata"]
        == raw["private_owner_metadata"]
    )
    with pytest.raises(TypeError):
        thread["revision"]


def test_historical_missing_time_stays_unknown_but_new_writes_require_recorded_time():
    _raw, item = initial()
    item.pop("created_at")
    historical = stored_item(item)
    assert historical.created_at is None
    assert "created_at" not in historical.storage_document()
    with pytest.raises(IntegrityViolation) as rejection:
        ThreadRepository.item_document(
            "record", "new", 2, "user_message", {"text": "New instruction."}, None
        )
    assert rejection.value.code == "integrity_violation"


@pytest.mark.parametrize(
    "changes",
    [
        {"status": "unknown"},
        {"task": "unknown"},
        {"lane": "unknown"},
        {"status": "running"},
        {"current_draft": {"item_id": "draft", "revision": "1"}},
        {"work": {"prepared": {}, "ready": "true"}},
    ],
)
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
    with pytest.raises(IntegrityViolation) as rejection:
        stored_thread(raw)
    assert rejection.value.code == "integrity_violation"


def test_work_datetimes_and_claim_are_validated_with_only_an_attempt_pointer():
    raw, _item = initial()
    at = raw["created_at"]
    work = queued_work({}, WorkerPolicy(), at)
    work.pop("prepared")
    work["attempt_item_id"] = "attempt"
    raw.update(status="running", current_attempt_id="attempt", work=work)
    raw["work"]["token"] = "claim"
    record = stored_thread(raw)
    assert record.require_work().not_before == at
    assert record.require_work().deadline > at
    assert record.require_claim_token() == "claim"
    assert record.require_work().attempt_item_id == "attempt"
    assert "prepared" not in record.require_work().model_dump()
    for field in ("not_before", "deadline"):
        corrupt = deepcopy(raw)
        corrupt["work"][field] = "2026-09-30T00:00:00Z"
        with pytest.raises(IntegrityViolation) as rejection:
            stored_thread(corrupt)
        assert rejection.value.code == "integrity_violation"


@pytest.mark.parametrize(
    "kind,body",
    [
        ("attempt", {"attempt_id": "attempt"}),
        ("draft", {"attempt_id": "attempt", "revision": "1", "content": {}}),
    ],
)
def test_existing_body_models_validate_selected_item_kinds(kind, body):
    _raw, item = initial()
    item.update(type=kind, body=body)
    with pytest.raises(IntegrityViolation) as rejection:
        stored_item(item)
    assert rejection.value.code == "integrity_violation"


def test_attempt_envelope_rejects_opaque_extension_facts_and_validates_known_fields():
    _raw, item = initial()
    body = make_attempt(prepared_annotation(), ("record:initial",)).model_dump(
        mode="json"
    )
    item.update(type="attempt", body=body)
    assert stored_item(item).body.attempt_id == body["attempt_id"]
    assert stored_item(item).storage_document()["body"] == body
    body["opaque_metadata"] = {"recorded": "untyped value"}
    with pytest.raises(IntegrityViolation) as rejection:
        stored_item(item)
    assert rejection.value.code == "integrity_violation"
    body.pop("opaque_metadata")
    body["attempt_id"] = 42
    with pytest.raises(IntegrityViolation) as rejection:
        stored_item(item)
    assert rejection.value.code == "integrity_violation"


@pytest.mark.parametrize(
    "kind",
    [
        "user_message",
        "documents",
        "attempt",
        "draft",
        "status",
        "accepted",
        "model_review",
        "cq_review",
        "artifact_review",
        "extraction_review",
        "stage_checkpoint",
        "stage_review",
        "cq_decision",
        "carry_forward",
        "compaction",
    ],
)
def test_every_item_kind_rejects_an_unvalidated_empty_payload(kind):
    _raw, item = initial()
    item.update(type=kind, body={})
    with pytest.raises(IntegrityViolation) as failure:
        stored_item(item)
    assert failure.value.code == "integrity_violation"


@pytest.mark.asyncio
async def test_corrupt_queued_work_is_rejected_before_claim_write():
    raw, _item = initial()
    raw["work"] = queued_work({"kind": "unknown"}, WorkerPolicy(), raw["created_at"])
    database = {
        "threads": SimpleNamespace(
            find_one=AsyncMock(return_value=raw), find_one_and_update=AsyncMock()
        ),
        "thread_items": SimpleNamespace(),
    }
    repository = ThreadRepository(database)
    with pytest.raises(IntegrityViolation) as rejection:
        await ThreadQueue(repository).claim()
    assert rejection.value.code == "integrity_violation"
    database["threads"].find_one_and_update.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_command_projection_is_rejected_before_cas_write():
    raw, _item = initial()
    raw["pending_item"] = None
    database = {
        "threads": SimpleNamespace(
            find_one=AsyncMock(return_value=raw), find_one_and_update=AsyncMock()
        ),
        "thread_items": SimpleNamespace(find_one=AsyncMock(return_value=None)),
    }
    repository = ThreadRepository(database)
    with pytest.raises(IntegrityViolation) as rejection:
        await repository.record_item(
            "record",
            ThreadScope(project_id="rg", owner_id="alice"),
            expected_revision=1,
            changes={"status": "running"},
            item=AuditItem(item_id="invalid", kind="status", body={"to": "running"}),
        )
    assert rejection.value.code == "integrity_violation"
    database["threads"].find_one_and_update.assert_not_awaited()


@pytest.mark.asyncio
async def test_unknown_workflow_is_rejected_before_thread_insert():
    raw, _item = initial()
    database = {
        "threads": SimpleNamespace(insert_one=AsyncMock()),
        "thread_items": SimpleNamespace(),
    }
    repository = ThreadRepository(database)
    with pytest.raises(IntegrityViolation) as rejection:
        await repository.create(
            ThreadCreate(
                thread_id="unknown",
                project_id="rg",
                owner_id="alice",
                task="unknown",
                branch="main",
                documents=stored_thread(raw).documents,
                initial_message="Prepare this source.",
            )
        )
    assert rejection.value.code == "integrity_violation"
    database["threads"].insert_one.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_repository_reads_and_scoped_selectors_keep_exact_audit_identity(
    disposable_mongo,
):
    repository = ThreadRepository(disposable_mongo)
    raw, first = initial()
    raw["pending_item"] = None
    await repository.threads.insert_one(raw)
    await repository.items.insert_one(first)
    thread = await repository.get(
        "record", ThreadScope(project_id="rg", owner_id="alice")
    )
    at = raw["created_at"]

    def checkpoint(run_id, ordinal):
        body = {
            "schema_version": 1,
            "run_id": run_id,
            "ordinal": ordinal,
            "input_sha256": "1" * 64,
            "prompt_sha256": "2" * 64,
            "prompt_source_sha256": "3" * 64,
            "previous_checkpoint_sha256": None,
            "resolved_workflow_sha256": "6" * 64,
            "stage": {
                "stage_id": "plan",
                "source_id": None,
                "proposal_kind": None,
                "proposal": None,
                "report": {"valid": False, "issues": []},
                "transcript": [],
                "usage_by_call": [],
                "rounds": [],
                "candidate": None,
            },
            "bound_inputs_sha256": "4" * 64,
            "rendered_messages_sha256": "5" * 64,
            "calls_used": 0,
            "estimated_tokens_used": 0,
        }
        return {**body, "checkpoint_sha256": json_sha256(body)}

    review_hashes = {
        "input_sha256": "1" * 64,
        "prompt_sha256": "2" * 64,
        "output_sha256": "3" * 64,
    }
    bodies = [
        ("stage_checkpoint", checkpoint("attempt", 0)),
        ("stage_checkpoint", checkpoint("other-attempt", 0)),
        ("stage_checkpoint", checkpoint("attempt", 1)),
        (
            "model_review",
            {
                "draft_item_id": "draft",
                "draft_revision": 1,
                "reviewer_id": "alice",
                "decision": "reviewed",
                **review_hashes,
            },
        ),
        (
            "model_review",
            {
                "draft_item_id": "draft",
                "draft_revision": 2,
                "reviewer_id": "alice",
                "decision": "reviewed",
                **review_hashes,
            },
        ),
        (
            "model_review",
            {
                "draft_item_id": "draft",
                "draft_revision": 1,
                "reviewer_id": "bob",
                "decision": "reviewed",
                **review_hashes,
            },
        ),
    ]
    for sequence, (kind, body) in enumerate(bodies, start=2):
        await repository.items.insert_one(
            await repository.storage.freeze(
                stored_item(
                    repository.item_document(
                        "record", f"item-{sequence}", sequence, kind, body, at
                    )
                )
            )
        )
    await repository.items.insert_one(
        await repository.storage.freeze(
            stored_item(
                repository.item_document(
                    "other-thread",
                    "private-item",
                    1,
                    "stage_checkpoint",
                    checkpoint("attempt", 0),
                    at,
                )
            )
        )
    )
    assert [
        row.item_id
        for row in await repository.checkpoint_items(
            thread, "attempt", through_ordinal=0
        )
    ] == ["item-2"]
    assert [
        row.item_id for row in await repository.checkpoint_items(thread, "attempt")
    ] == ["item-2", "item-4"]
    assert [
        row.item_id
        for row in await repository.saved_artifact_items(
            thread, after_sequence=2, limit=1
        )
    ] == ["item-3", "item-4"]
    assert (
        await repository.review_decision_item(thread, "draft", "model_review")
    ).item_id == "item-5"
    assert await repository.review_decision_item(thread, "draft", "cq_review") is None
    assert (
        await repository.review_decision_item(thread, "other-draft", "model_review")
        is None
    )
    extraction_review = {
        "draft_revision": 1,
        "decision": "reviewed",
        "candidate_sha256": "1" * 64,
        "run_input_sha256": "2" * 64,
        "reviewer_id": "alice",
        "authority": "draft",
        "release_authorized": False,
    }
    await repository.items.insert_one(
        repository.item_document(
            "other-thread",
            "private-review",
            2,
            "extraction_review",
            {"draft_item_id": "draft", **extraction_review},
            at,
        )
    )
    await repository.items.insert_one(
        repository.item_document(
            "record",
            "same-type-other-draft",
            8,
            "extraction_review",
            {"draft_item_id": "other-draft", **extraction_review},
            at,
        )
    )
    assert await repository.extraction_review_item(thread, "draft") is None
    await repository.items.insert_one(
        repository.item_document(
            "record",
            "exact-review",
            9,
            "extraction_review",
            {"draft_item_id": "draft", **extraction_review},
            at,
        )
    )
    assert (
        await repository.extraction_review_item(thread, "draft")
    ).item_id == "exact-review"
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
    await repository.items.update_one(
        {"item_id": first["item_id"]}, {"$set": {"body.text": 42}}
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await repository.item_for(thread, first["item_id"])
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as rejection:
        await repository.items_for("record", scope)
    assert rejection.value.code == "integrity_violation"
    await repository.threads.update_one(
        {"_id": "record"}, {"$set": {"status": "unknown"}}
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await repository.get("record", scope)
    assert rejection.value.code == "integrity_violation"
    with pytest.raises(IntegrityViolation) as rejection:
        await repository.list_for(scope, corpus_id="rg")
    assert rejection.value.code == "integrity_violation"
