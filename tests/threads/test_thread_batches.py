"""Atomic batch publication and exact owner-scoped replay on replica Mongo."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from bson import BSON

from datamodel_workflow.threads.batches import BatchService
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.worker import ThreadWorker
from datamodel_workflow.runtime.generation import WorkflowExecutor
from tests.support.batches import request, scope, source

pytest_plugins = ("tests.support.mongo", "tests.support.batches")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_history_filters_before_stable_pages_and_rejects_foreign_cursors(
    batch_env,
):
    env = batch_env
    for identifier in ("history_a", "history_b", "newer", "foreign", "different"):
        response = await env.client.post(
            "/api/thread-batches", json=request(identifier)
        )
        assert response.status_code == 202, response.text
    await env.db.thread_batches.update_one(
        {"_id": "foreign"}, {"$set": {"owner_id": "bob"}}
    )
    await env.repository.threads.update_many(
        {"_id": {"$in": ["foreign_000", "foreign_001"]}}, {"$set": {"owner_id": "bob"}}
    )
    timestamp = datetime(2026, 9, 20, 12, tzinfo=UTC)
    await env.db.thread_batches.update_many({}, {"$set": {"created_at": timestamp}})
    await env.db.thread_batches.update_one(
        {"_id": "newer"},
        {
            "$set": {
                "created_at": timestamp + timedelta(days=1),
            }
        },
    )
    await env.repository.threads.update_one(
        {"_id": "history_a_001"}, {"$set": {"status": "failed"}}
    )
    await env.repository.threads.update_one(
        {"_id": "history_b_001"}, {"$set": {"status": "failed"}}
    )
    filters = {
        "branch": "review",
        "task": "annotation",
        "document_id": "source2",
        "corpus_id": "rg",
        "status": "failed",
        "q": "Find persons",
        "limit": 1,
        "created_after": timestamp.isoformat(),
        "created_before": timestamp.isoformat(),
    }
    first = await env.client.get("/api/thread-batches", params=filters)
    assert first.status_code == 200, first.text
    assert [row["batch_id"] for row in first.json()] == ["history_b"]
    second = await env.client.get(
        "/api/thread-batches", params={**filters, "after": "history_b"}
    )
    assert [row["batch_id"] for row in second.json()] == ["history_a"]
    assert (
        await env.client.get(
            "/api/thread-batches", params={**filters, "after": "history_a"}
        )
    ).json() == []
    for cursor in ("foreign", "newer", "different"):
        response = await env.client.get(
            "/api/thread-batches", params={**filters, "after": cursor}
        )
        assert response.status_code == 404, response.text
    for override in (
        {"q": ".*"},
        {"task": "datamodel"},
        {"corpus_id": "other"},
        {"document_id": "missing"},
    ):
        assert (
            await env.client.get("/api/thread-batches", params={**filters, **override})
        ).json() == []
    assert (
        await env.client.get("/api/thread-batches", params={**filters, "limit": 201})
    ).status_code == 422
    rejection = await env.client.get(
        "/api/thread-batches",
        params={
            **filters,
            "created_after": (timestamp + timedelta(days=1)).isoformat(),
        },
    )
    assert rejection.status_code == 422, rejection.text
    assert rejection.json()["detail"]["code"] == "thread.history.bounds_reversed"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_history_can_page_beyond_the_former_fifty_manifest_limit(batch_env):
    env = batch_env
    for position in range(51):
        response = await env.client.post(
            "/api/thread-batches", json=request(f"many_{position:03d}", ["source1"])
        )
        assert response.status_code == 202, response.text
    params = {"branch": "review", "limit": 50}
    first = await env.client.get("/api/thread-batches", params=params)
    assert len(first.json()) == 50
    second = await env.client.get(
        "/api/thread-batches", params={**params, "after": first.json()[-1]["batch_id"]}
    )
    assert len(second.json()) == 1
    assert len({row["batch_id"] for row in first.json() + second.json()}) == 51


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_link_upgrade_is_bounded_idempotent_and_preserves_frozen_audit(
    batch_env,
):
    env = batch_env
    for identifier in ("old_a", "old_b"):
        assert (
            await env.client.post("/api/thread-batches", json=request(identifier))
        ).status_code == 202
    audits = await env.db.thread_items.find({}).sort("_id", 1).to_list(None)
    await env.repository.threads.update_many({}, {"$unset": {"batch_id": ""}})
    batches = BatchService(env.service, max_batch_documents=200)
    dry = await batches.migrate_links(limit=1)
    assert dry == {"scanned": 1, "pending": 2, "linked": 0, "next_after": "old_a"}
    assert (
        await env.repository.threads.count_documents({"batch_id": {"$exists": True}})
        == 0
    )
    first = await batches.migrate_links(limit=1, apply=True)
    assert first["linked"] == 2 and first["next_after"] == "old_a"
    assert (await batches.migrate_links(limit=1, apply=True))["linked"] == 0
    second = await batches.migrate_links(after=first["next_after"], limit=1, apply=True)
    assert second == {"scanned": 1, "pending": 2, "linked": 2, "next_after": None}
    assert await env.db.thread_items.find({}).sort("_id", 1).to_list(None) == audits
    restored = await env.client.get(
        "/api/thread-batches",
        params={"branch": "review", "status": "queued", "corpus_id": "rg"},
    )
    assert {row["batch_id"] for row in restored.json()} == {"old_a", "old_b"}


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "conflict", [{"batch_id": "different_parent"}, {"owner_id": "other"}]
)
async def test_batch_link_upgrade_validates_complete_page_before_writing(
    batch_env, conflict
):
    env = batch_env
    for identifier in ("old_a", "old_b"):
        assert (
            await env.client.post("/api/thread-batches", json=request(identifier))
        ).status_code == 202
    await env.repository.threads.update_many({}, {"$unset": {"batch_id": ""}})
    await env.repository.threads.update_one({"_id": "old_b_000"}, {"$set": conflict})
    before = await env.repository.threads.find({}).sort("_id", 1).to_list(None)
    with pytest.raises(IntegrityViolation) as rejection:
        await BatchService(env.service, max_batch_documents=200).migrate_links(
            apply=True
        )
    assert rejection.value.code == "integrity_violation"
    assert await env.repository.threads.find({}).sort("_id", 1).to_list(None) == before


@pytest.mark.integration
@pytest.mark.asyncio
async def test_atomic_start_replay_scope_and_audit(batch_env):
    env = batch_env
    started = await env.client.post("/api/thread-batches", json=request("batch_1"))
    assert started.status_code == 202, started.text
    result = started.json()
    assert result["total"] == 2
    assert "scheduling_state" not in result and "scheduled" not in result
    assert [item["status"] for item in result["items"]] == ["queued", "queued"]
    manifest = await env.db.thread_batches.find_one({"_id": "batch_1"})
    assert "prepared" not in manifest
    assert len(BSON.encode(manifest)) < 100_000
    for position in range(2):
        child_id = f"batch_1_{position:03d}"
        child = await env.repository.get(child_id, scope())
        items = (
            await env.repository.items.find({"thread_id": child_id})
            .sort("sequence", 1)
            .to_list(3)
        )
        assert [item["type"] for item in items] == ["user_message", "attempt"]
        assert child.pending_item is None and child.revision == 2
        assert child.work.ready is True
        assert child.work.attempt_item_id == items[1]["item_id"]
        assert "prepared" not in child.work.model_dump()
        prepared = await env.repository.prepared_for(child)
        assert prepared.document.document_id == result["items"][position]["document_id"]
    replay = await env.client.post("/api/thread-batches", json=request("batch_1"))
    assert replay.status_code == 202 and replay.json()["batch_id"] == "batch_1"
    assert env.prepared_calls == ["source1", "source2"]
    assert (
        await env.client.post(
            "/api/thread-batches",
            json={
                **request("batch_1"),
                "intent": "Other",
            },
        )
    ).status_code == 409
    assert (
        await env.client.get(
            "/api/thread-batches/batch_1", headers={"x-test-owner": "bob"}
        )
    ).status_code == 404
    env.allowed_branches.clear()
    assert (
        await env.client.get("/api/thread-batches?branch=review")
    ).status_code == 403
    env.allowed_branches.add("review")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_released_batch_dispatch_freezes_exact_authority_and_replays_without_preparation(
    batch_env,
):
    env = batch_env
    body = {
        **request("released"),
        "task": "extraction",
        "release_sha256": env.release_ref.release_sha256,
        "candidate_sha256": env.candidate.candidate_sha256,
    }
    started = await env.client.post("/api/thread-batches", json=body)
    assert started.status_code == 202, started.text
    result = started.json()
    assert result["authority"] == "released" and result["release_authorized"] is True
    assert result["release_sha256"] == env.release_ref.release_sha256
    assert env.candidate_calls == []
    assert [entry[1] for entry in env.released_calls] == ["source1", "source2"]
    for position in range(2):
        child = await env.repository.get(f"released_{position:03d}", scope())
        assert child.batch_id == "released"
        assert (await env.repository.prepared_for(child)).release == env.release_ref
    replay = await env.client.post("/api/thread-batches", json=body)
    assert replay.status_code == 202 and len(env.released_calls) == 2
    listed = await env.client.get("/api/thread-batches", params={"branch": "review"})
    assert listed.json()[0]["release_sha256"] == env.release_ref.release_sha256
    assert await env.db.accepted_results.count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_released_batch_rejects_mixed_missing_foreign_and_changed_pins_without_children(
    batch_env,
):
    env = batch_env
    base = {
        **request("rejected_release"),
        "task": "extraction",
        "release_sha256": env.release_ref.release_sha256,
        "candidate_sha256": env.candidate.candidate_sha256,
    }
    for overrides in (
        {"model_draft": env.draft.model_dump(mode="json")},
        {"candidate_sha256": None},
    ):
        response = await env.client.post(
            "/api/thread-batches", json={**base, **overrides}
        )
        assert response.status_code == 422, response.text
        assert [
            (error["type"], error["loc"], error["msg"])
            for error in response.json()["detail"]
        ] == [
            (
                "value_error",
                ["body"],
                "Value error, extraction batch requires a candidate hash and either a saved draft or released contract",
            ),
        ]
    missing_release = await env.client.post(
        "/api/thread-batches", json={**base, "release_sha256": "f" * 64}
    )
    assert missing_release.status_code == 404, missing_release.text
    assert missing_release.json()["detail"]["code"] == "not_found"
    changed_candidate = await env.client.post(
        "/api/thread-batches", json={**base, "candidate_sha256": "0" * 64}
    )
    assert changed_candidate.status_code == 422, changed_candidate.text
    assert (
        changed_candidate.json()["detail"]["code"]
        == "extraction.batch.candidate_mismatch"
    )
    foreign = await env.client.post(
        "/api/thread-batches", json=base, headers={"x-test-owner": "bob"}
    )
    assert foreign.status_code == 404
    assert await env.db.thread_batches.count_documents({}) == 0
    assert await env.repository.threads.count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_batch_reuses_frozen_draft_candidate_and_worker(batch_env):
    env = batch_env
    body = {
        **request("extract_1"),
        "task": "extraction",
        "model_draft": env.draft.model_dump(mode="json"),
        "candidate_sha256": env.candidate.candidate_sha256,
    }
    started = await env.client.post("/api/thread-batches", json=body)
    assert started.status_code == 202, started.text
    result = started.json()
    assert result["authority"] == "draft" and result["release_authorized"] is False
    assert result["candidate_sha256"] == env.candidate.candidate_sha256
    assert env.candidate_calls == ["review"]
    assert env.extraction_calls == ["source1", "source2"]
    for position, document_id in enumerate(body["document_ids"]):
        child = await env.repository.get(f"extract_1_{position:03d}", scope())
        assert child.task == "extraction" and child.lane == "batch"
        assert child.model_draft == env.draft
        prepared = await env.repository.prepared_for(child)
        assert prepared.kind == "extraction"
        assert prepared.source.document.document_id == document_id
        assert prepared.candidate.candidate_sha256 == env.candidate.candidate_sha256

    replay = await env.client.post("/api/thread-batches", json=body)
    assert replay.status_code == 202
    assert env.candidate_calls == ["review"] and len(env.extraction_calls) == 2
    await ThreadWorker(
        env.service.queue,
        WorkflowExecutor(1),
        policy=WorkerPolicy(poll_seconds=0.01),
    ).run(stop=asyncio.Event(), until_idle=True)
    terminal = (await env.client.get("/api/thread-batches/extract_1")).json()
    assert terminal["finished"] == 2
    assert all(item["draft_item_id"] for item in terminal["items"])
    assert all(item["status"] == "needs_input" for item in terminal["items"])
    assert await env.db.accepted_results.count_documents({}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_batch_rejects_candidate_mismatch_without_children(batch_env):
    env = batch_env
    body = {
        **request("extract_wrong"),
        "task": "extraction",
        "model_draft": env.draft.model_dump(mode="json"),
        "candidate_sha256": "0" * 64,
    }
    rejected = await env.client.post("/api/thread-batches", json=body)
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()["detail"]["code"] == "extraction.batch.candidate_mismatch"
    assert await env.db.thread_batches.find_one({"_id": "extract_wrong"}) is None
    assert await env.repository.threads.find_one({"_id": "extract_wrong_000"}) is None
    assert env.extraction_calls == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_batch_child_failure_does_not_replay_sibling(batch_env):
    env = batch_env
    body = {
        **request("extract_partial"),
        "task": "extraction",
        "model_draft": env.draft.model_dump(mode="json"),
        "candidate_sha256": env.candidate.candidate_sha256,
    }
    started = await env.client.post("/api/thread-batches", json=body)
    assert started.status_code == 202
    calls: list[str] = []

    async def execute(prepared, context):
        document_id = prepared.source.document.document_id
        calls.append(document_id)
        assert context.owner_id == "alice"
        if document_id == "source1":
            raise RuntimeError("injected failure")
        return {
            "kind": "extraction",
            "candidate_sha256": prepared.candidate.candidate_sha256,
            "run_input_sha256": prepared.input_sha256,
            "status": "needs_review",
            "report": {"valid": False, "issues": []},
            "proposal": None,
            "checker_report": None,
            "unassessed_cqs": [],
            "interpretation_present": False,
            "turns": [],
        }, False

    worker = ThreadWorker(
        env.service.queue,
        execute,
        policy=WorkerPolicy(poll_seconds=0.01),
    )
    await worker.run(stop=asyncio.Event(), until_idle=True)
    result = (await env.client.get("/api/thread-batches/extract_partial")).json()
    assert result["finished"] == 2
    assert [(item["document_id"], item["status"]) for item in result["items"]] == [
        ("source1", "failed"),
        ("source2", "needs_input"),
    ]
    assert sorted(calls) == ["source1", "source2"]
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert sorted(calls) == ["source1", "source2"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_three_large_children_do_not_hit_parent_document_limit(batch_env):
    env = batch_env
    env.padding[0] = 5_800_000
    response = await env.client.post(
        "/api/thread-batches", json=request("large", ["source1", "source2", "source3"])
    )
    assert response.status_code == 202, response.text[:300]
    manifest = await env.db.thread_batches.find_one({"_id": "large"})
    children = [
        await env.repository.get(f"large_{position:03d}", scope())
        for position in range(3)
    ]
    hydrated = [await env.repository.prepared_for(child) for child in children]
    assert (
        sum(len(BSON.encode(run.model_dump(mode="json"))) for run in hydrated)
        > 16 * 1024 * 1024
    )
    assert all(
        len(BSON.encode(run.model_dump(mode="json"))) < 7 * 1024 * 1024
        for run in hydrated
    )
    assert all(
        len(BSON.encode(child.model_dump(mode="python", by_alias=True))) < 100_000
        for child in children
    )
    assert len(BSON.encode(manifest)) < 100_000


@pytest.mark.integration
@pytest.mark.asyncio
async def test_child_collision_aborts_root_and_all_new_children(batch_env):
    env = batch_env
    existing = await env.repository.create(
        ThreadCreate(
            project_id="rg",
            owner_id="alice",
            thread_id="collision_001",
            task="annotation",
            branch="review",
            lane="interactive",
            initial_message="Other intent",
            documents=(source("source2", "v0", "Other source"),),
        )
    )
    response = await env.client.post("/api/thread-batches", json=request("collision"))
    assert response.status_code == 409
    assert await env.db.thread_batches.find_one({"_id": "collision"}) is None
    assert await env.repository.threads.find_one({"_id": "collision_000"}) is None
    assert (
        await env.repository.items.count_documents({"thread_id": "collision_000"}) == 0
    )
    assert await env.repository.get("collision_001", scope()) == existing


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_same_id_has_one_commit_and_idempotent_response(batch_env):
    env = batch_env
    responses = await asyncio.gather(
        *(
            env.client.post("/api/thread-batches", json=request("concurrent"))
            for _ in range(2)
        )
    )
    assert [response.status_code for response in responses] == [202, 202]
    assert await env.db.thread_batches.count_documents({"_id": "concurrent"}) == 1
    assert (
        await env.repository.threads.count_documents(
            {"_id": {"$regex": "^concurrent_"}}
        )
        == 2
    )
    assert (
        await env.repository.items.count_documents(
            {"thread_id": {"$regex": "^concurrent_"}}
        )
        == 4
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_lost_response_after_commit_replays_without_repreparing(
    batch_env, monkeypatch
):
    env = batch_env
    original_status = BatchService.status
    fail_once = True

    async def status(self, batch_id, owner):
        nonlocal fail_once
        if fail_once:
            fail_once = False
            raise RuntimeError("response lost after commit")
        return await original_status(self, batch_id, owner)

    monkeypatch.setattr(BatchService, "status", status)
    failure = await env.client.post(
        "/api/thread-batches", json=request("lost_response")
    )
    assert failure.status_code == 500
    assert failure.json()["detail"]["code"] == "internal_error"
    assert "response lost" not in failure.text
    assert await env.db.thread_batches.count_documents({"_id": "lost_response"}) == 1
    replay = await env.client.post("/api/thread-batches", json=request("lost_response"))
    assert replay.status_code == 202 and replay.json()["total"] == 2
    assert env.prepared_calls == ["source1", "source2"]
    assert (
        await env.repository.threads.count_documents(
            {"_id": {"$regex": "^lost_response_"}}
        )
        == 2
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_no_worker_or_reader_sees_uncommitted_children(batch_env):
    env = batch_env
    entered = asyncio.Event()
    release = asyncio.Event()
    original_items = env.repository.items

    class PausedItems:
        def __getattr__(self, name):
            return getattr(original_items, name)

        async def insert_one(self, item, *, session):
            result = await original_items.insert_one(item, session=session)
            if item["thread_id"] == "paused_001" and item["type"] == "attempt":
                entered.set()
                await asyncio.wait_for(release.wait(), 10)
            return result

    env.repository.items = PausedItems()
    started = asyncio.create_task(
        env.client.post("/api/thread-batches", json=request("paused"))
    )
    try:
        await asyncio.wait_for(entered.wait(), 10)
        assert await env.db.thread_batches.find_one({"_id": "paused"}) is None
        assert await env.repository.threads.find_one({"_id": "paused_000"}) is None
        assert await env.service.queue.claim() is None
    finally:
        release.set()
    response = await started
    assert response.status_code == 202
    assert (await env.client.get("/api/thread-batches/paused")).json()["total"] == 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_interrupted_transaction_leaves_no_manifest_children_or_items(batch_env):
    env = batch_env
    original_items = env.repository.items

    class BrokenItems:
        def __getattr__(self, name):
            return getattr(original_items, name)

        async def insert_one(self, item, *, session):
            if item["thread_id"] == "broken_001":
                raise RuntimeError("injected transaction failure")
            return await original_items.insert_one(item, session=session)

    env.repository.items = BrokenItems()
    failure = await env.client.post("/api/thread-batches", json=request("broken"))
    assert failure.status_code == 500
    assert failure.json()["detail"]["code"] == "internal_error"
    assert "injected transaction" not in failure.text
    assert await env.db.thread_batches.find_one({"_id": "broken"}) is None
    assert (
        await env.repository.threads.count_documents({"_id": {"$regex": "^broken_"}})
        == 0
    )
    assert (
        await original_items.count_documents({"thread_id": {"$regex": "^broken_"}}) == 0
    )
