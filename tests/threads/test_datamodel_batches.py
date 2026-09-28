"""Composed datamodel cohorts reuse frozen child threads and independent reviews."""

from __future__ import annotations

import pytest

from src.datamodel_workflow.threads.config import WorkflowConfig
from tests.support.batches import request, scope

pytest_plugins = ("tests.support.mongo", "tests.support.batches")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_cohort_preview_freezes_independent_children_and_replays(batch_env):
    env = batch_env
    body = {**request("model_batch"), "task": "datamodel"}
    preview = await env.client.post("/api/thread-batches/preview", json={
        key: value for key, value in body.items() if key != "batch_id"
    })
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert view["task"] == "datamodel"
    assert [item["document_id"] for item in view["items"]] == ["source1", "source2"]
    assert [item["preview"]["sources"][0]["document_id"] for item in view["items"]] == [
        "source1", "source2",
    ]
    assert all(len(item["preview"]["sources"]) == 1 for item in view["items"])
    assert len({item["preview"]["prepared_input_sha256"] for item in view["items"]}) == 2
    assert len(view["prepared_input_sha256"]) == 64
    assert await env.db.thread_batches.find_one({"_id": "model_batch"}) is None

    started = await env.client.post("/api/thread-batches", json={
        **body, "expected_prepared_sha256": view["prepared_input_sha256"],
    })
    assert started.status_code == 202, started.text
    assert started.json()["finished"] == 0
    assert env.frozen_calls == [("source1", "source2")]
    for position, document_id in enumerate(body["document_ids"]):
        child = await env.repository.get(f"model_batch_{position:03d}", scope())
        assert child["task"] == "datamodel" and child["lane"] == "batch"
        assert [item["document_id"] for item in child["documents"]] == [document_id]
        assert child["work"]["prepared"]["kind"] == "datamodel"
        assert child["work"]["prepared"]["prompt_sha256"] == view["items"][position]["preview"]["prompt"]["sha256"]
    replay = await env.client.post("/api/thread-batches", json={
        **body, "expected_prepared_sha256": view["prepared_input_sha256"],
    })
    assert replay.status_code == 202
    assert env.model_calls == ["source1", "source2", "source1", "source2"]
    assert env.frozen_calls == [("source1", "source2")]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_material_alias_can_be_primary_for_one_child(batch_env):
    env = batch_env
    env.model_material[0] = True
    body = {**request("model_material"), "task": "datamodel"}
    preview = await env.client.post("/api/thread-batches/preview", json={
        key: value for key, value in body.items() if key != "batch_id"
    })
    assert preview.status_code == 200, preview.text
    items = preview.json()["items"]
    assert [item["preview"]["materials"][0]["role"] for item in items] == [
        "reference", "primary",
    ]
    assert [len(item["preview"]["reference_materials"]) for item in items] == [1, 0]
    started = await env.client.post("/api/thread-batches", json={
        **body, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert started.status_code == 202, started.text
    assert env.frozen_calls == [("source1", "source2")]
    for position in range(2):
        child = await env.repository.get(f"model_material_{position:03d}", scope())
        assert len(child["documents"]) == 1
        assert child["work"]["prepared"]["prompt_sha256"] == items[position]["preview"]["prompt"]["sha256"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_cohort_stale_preview_rejects_all_children(batch_env):
    env = batch_env
    body = {**request("model_stale"), "task": "datamodel"}
    preview = await env.client.post("/api/thread-batches/preview", json={
        key: value for key, value in body.items() if key != "batch_id"
    })
    assert preview.status_code == 200, preview.text
    env.model_suffix[0] = " changed"
    rejected = await env.client.post("/api/thread-batches", json={
        **body, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert rejected.status_code == 409, rejected.text
    assert await env.db.thread_batches.find_one({"_id": "model_stale"}) is None
    assert await env.repository.threads.count_documents({"_id": {"$regex": "^model_stale_"}}) == 0
    assert env.frozen_calls == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_cohort_fresh_access_failure_aborts_atomic_publication(batch_env):
    env = batch_env
    body = {**request("model_denied"), "task": "datamodel"}
    preview = await env.client.post("/api/thread-batches/preview", json={
        key: value for key, value in body.items() if key != "batch_id"
    })
    assert preview.status_code == 200
    env.frozen_denied[0] = True
    response = await env.client.post("/api/thread-batches", json={
        **body, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert response.status_code == 403
    assert env.frozen_calls == [("source1", "source2")]
    assert await env.db.thread_batches.find_one({"_id": "model_denied"}) is None
    assert await env.repository.threads.count_documents({"_id": {"$regex": "^model_denied_"}}) == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_paused_stage_gate_does_not_count_as_finished_child(batch_env):
    env = batch_env
    body = {**request("model_gate"), "task": "datamodel"}
    preview = await env.client.post("/api/thread-batches/preview", json={
        key: value for key, value in body.items() if key != "batch_id"
    })
    started = await env.client.post("/api/thread-batches", json={
        **body, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert started.status_code == 202
    gate = {"attempt_id": "attempt", "stage_id": "questions",
            "checkpoint_item_id": "checkpoint", "checkpoint_sha256": "a" * 64}
    await env.repository.threads.update_one({"_id": "model_gate_000"}, {
        "$set": {"status": "needs_review", "pending_stage_review": gate},
    })
    paused = (await env.client.get("/api/thread-batches/model_gate")).json()
    assert paused["finished"] == 0
    assert paused["items"][0]["pending_stage_review"] == gate
    await env.repository.threads.update_one({"_id": "model_gate_000"}, {
        "$set": {"pending_stage_review": None, "current_draft": {"item_id": "draft"}},
    })
    terminal = (await env.client.get("/api/thread-batches/model_gate")).json()
    assert terminal["finished"] == 1
    assert terminal["items"][0]["draft_item_id"] == "draft"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_configured_batch_limit_rejects_all_tasks_before_child_preparation(batch_env):
    env = batch_env
    assert WorkflowConfig().max_batch_documents == 20
    assert WorkflowConfig(max_batch_documents=200).max_batch_documents == 200
    with pytest.raises(ValueError):
        WorkflowConfig(max_batch_documents=201)
    documents = [f"source{index}" for index in range(21)]
    for task in ("annotation", "datamodel", "extraction"):
        body = {**request(f"oversize_{task}", documents), "task": task}
        if task == "datamodel":
            body["expected_prepared_sha256"] = "a" * 64
        if task == "extraction":
            body.update({"model_draft": env.draft.model_dump(mode="json"),
                         "candidate_sha256": env.candidate.candidate_sha256})
        response = await env.client.post("/api/thread-batches", json=body)
        assert response.status_code == 422, (task, response.text)
        assert await env.db.thread_batches.find_one({"_id": body["batch_id"]}) is None
    assert env.prepared_calls == env.model_calls == env.extraction_calls == []
