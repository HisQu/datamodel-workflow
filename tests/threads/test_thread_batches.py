"""HTTP and persisted recovery checks for the bounded thread batch contract."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.generation.context import (
    AnnotationInput,
    CompletionSelection,
    SourceSection,
)
from src.datamodel_workflow.generation.prompts import PromptSource
from src.datamodel_workflow.generation.engine import prepare_annotation
from src.datamodel_workflow.generation.prompts import bundled_annotation_prompt
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.routes.thread_batches import create_batch_router
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.batches import BatchService
from src.datamodel_workflow.threads.models import ThreadCreate, ThreadScope
from src.datamodel_workflow.threads.queue import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadConflict, ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.asyncio
async def test_batch_listing_uses_summary_projection_and_one_child_query():
    class Cursor:
        def __init__(self, rows):
            self.rows = rows

        def sort(self, *_):
            return self

        def limit(self, *_):
            return self

        async def to_list(self, _):
            return self.rows

    class Collection:
        def __init__(self, rows):
            self.rows = rows
            self.calls = []
            self.database = {}

        def find(self, query, projection):
            self.calls.append((query, projection))
            return Cursor(self.rows)

    manifests = [{"_id": name, "owner_id": "alice", "project_id": "rg", "branch": "review",
                  "task": "annotation", "document_ids": [name + "-source"],
                  "created_at": "now", "scheduling_state": "complete"} for name in ("one", "two")]
    children = [{"_id": name + "_000", "branch": "review", "status": "queued",
                 "work": {"ready": True}} for name in ("one", "two")]
    batch_collection = Collection(manifests)
    thread_collection = Collection(children)
    thread_collection.database["thread_batches"] = batch_collection
    service = BatchService(SimpleNamespace(repository=SimpleNamespace(threads=thread_collection)))
    result = await service.list_for(ThreadScope(project_id="rg", owner_id="alice"), "review")
    assert [item["batch_id"] for item in result] == ["one", "two"]
    assert [item["scheduled"] for item in result] == [1, 1]
    assert len(batch_collection.calls) == len(thread_collection.calls) == 1
    assert "prepared" not in batch_collection.calls[0][1]
    assert "work.prepared" not in thread_collection.calls[0][1]


def scope():
    return ThreadScope(project_id="rg", owner_id="alice")


def source(document_id: str, revision: str = "v1", text: str | None = None):
    return document_reference(project_id="rg", corpus_id="rg", document_id=document_id,
                              revision=revision, text=text or f"Person {document_id}\nPlace")


def request(batch_id: str, document_ids: list[str] | None = None):
    return {"batch_id": batch_id, "branch": "review", "task": "annotation",
            "document_ids": document_ids or ["source1", "source2"], "intent": "Find persons",
            "selection": {"provider": "test", "model": "test"}}


@pytest_asyncio.fixture
async def batch_env(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, AcceptanceService(disposable_mongo), policy=WorkerPolicy())
    prepared_calls: list[str] = []
    allowed_branches = {"review"}

    async def prepare(body, owner):
        prepared_calls.append(body.document_id)
        text = f"Person {body.document_id}\nPlace"
        inputs = AnnotationInput(
            document=source(body.document_id),
            document_text=text, intent=body.intent,
            header=SourceSection(text=f"Person {body.document_id}", start=0, end=len(text) - 6),
            subentries=(SourceSection(text="Place", start=len(text) - 5, end=len(text)),),
            snapshot=DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
            selection=body.selection, configuration_sha256="d" * 64,
            guidelines="### Kategorie: Names\n#### Label: Person", feedback_limit=0,
        )
        return prepare_annotation(inputs, prompt_yaml=bundled_annotation_prompt(), source=PromptSource(
            repository="HisQu/Prompts", commit_sha="c" * 40,
            path="prompts/rg_annotation_v1.yaml", scope="default",
        ))

    async def check_branch(branch):
        if branch not in allowed_branches:
            raise HTTPException(403, "branch access denied")

    async def service_factory():
        return service

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(create_batch_router(project_id="rg", service_factory=service_factory,
                                           prepare=prepare, check_branch=check_branch))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield SimpleNamespace(db=disposable_mongo, repository=repository, service=service,
                              client=client, prepared_calls=prepared_calls, prepare=prepare,
                              allowed_branches=allowed_branches)


async def start(env, batch_id: str, document_ids: list[str] | None = None):
    response = await env.client.post("/api/thread-batches", json=request(batch_id, document_ids))
    assert response.status_code == 202, response.text
    return response.json()


async def bare_child(env, batch_id: str, position: int, document_id: str):
    child_id = f"{batch_id}_{position:03d}"
    await env.repository.threads.delete_one({"_id": child_id})
    await env.repository.items.delete_many({"thread_id": child_id})
    await env.repository.create(ThreadCreate(
        project_id="rg", owner_id="alice", thread_id=child_id, task="annotation",
        branch="review", lane="batch", initial_message="Find persons",
        documents=(source(document_id),),
    ))
    await env.db["thread_batches"].update_one({"_id": batch_id}, {
        "$set": {"scheduling_state": "pending"},
    })


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_start_is_idempotent_scoped_and_status_is_projected(batch_env, monkeypatch):
    env = batch_env
    started = await start(env, "batch_1")
    assert started["scheduled"] == 2
    assert [item["status"] for item in started["items"]] == ["queued", "queued"]
    assert all(item["scheduled"] for item in started["items"])
    assert (await start(env, "batch_1"))["scheduled"] == 2
    assert env.prepared_calls == ["source1", "source2"]
    changed = await env.client.post("/api/thread-batches", json={
        **request("batch_1"), "intent": "Changed",
    })
    assert changed.status_code == 409
    assert (await env.client.get("/api/thread-batches/batch_1",
                                 headers={"x-test-owner": "bob"})).status_code == 404
    assert (await env.client.post("/api/thread-batches/batch_1/retry-scheduling",
                                  headers={"x-test-owner": "bob"})).status_code == 404
    env.allowed_branches.clear()
    assert (await env.client.get("/api/thread-batches?branch=review")).status_code == 403
    assert (await env.client.post("/api/thread-batches/batch_1/retry-scheduling")).status_code == 403
    env.allowed_branches.add("review")

    async def no_full_manifest(*_):
        raise AssertionError("status must not load frozen prepared work")

    with monkeypatch.context() as patch:
        patch.setattr(BatchService, "get", no_full_manifest)
        assert (await env.client.get("/api/thread-batches/batch_1")).status_code == 200


@pytest.mark.integration
@pytest.mark.asyncio
async def test_worker_recovers_bare_child_after_create_without_repreparing(batch_env):
    env = batch_env
    await start(env, "batch_1")
    await bare_child(env, "batch_1", 1, "source2")
    before = (await env.client.get("/api/thread-batches/batch_1")).json()
    assert before["scheduled"] == 1
    assert before["items"][1]["status"] == "scheduling"
    assert before["items"][1]["scheduled"] is False
    assert await BatchService(env.service).reconcile_pending("rg") == 1
    recovered = (await env.client.get("/api/thread-batches/batch_1")).json()
    assert recovered["scheduled"] == 2
    assert recovered["items"][1]["status"] == "queued"
    assert recovered["items"][1]["scheduled"] is True
    manifest = await env.db["thread_batches"].find_one({"_id": "batch_1"})
    child = await env.repository.threads.find_one({"_id": "batch_1_001"})
    assert child["work"]["prepared"] == manifest["prepared"][1]
    assert env.prepared_calls == ["source1", "source2"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_reconcilers_do_not_mask_a_scheduled_child(batch_env, monkeypatch):
    env = batch_env
    await start(env, "batch_1")
    await bare_child(env, "batch_1", 1, "source2")
    arrived = 0
    gate = asyncio.Event()
    winner_done = asyncio.Event()
    original_enqueue = env.service.queue.enqueue

    async def contested_enqueue(*args, **kwargs):
        nonlocal arrived
        arrived += 1
        if arrived == 2:
            gate.set()
        await asyncio.wait_for(gate.wait(), 5)
        try:
            return await original_enqueue(*args, **kwargs)
        except ThreadConflict:
            await asyncio.wait_for(winner_done.wait(), 5)
            raise

    with monkeypatch.context() as patch:
        patch.setattr(env.service.queue, "enqueue", contested_enqueue)
        tasks = [asyncio.create_task(batch_service.reconcile(await batch_service.get(
            "batch_1", scope()))) for batch_service in (BatchService(env.service), BatchService(env.service))]
        for task in tasks:
            task.add_done_callback(lambda _: winner_done.set())
        await asyncio.gather(*tasks)

    manifest = await env.db["thread_batches"].find_one({"_id": "batch_1"})
    assert arrived == 2
    assert not manifest.get("schedule_errors")
    status = (await env.client.get("/api/thread-batches/batch_1")).json()
    assert status["scheduled"] == 2
    assert status["scheduling_state"] == "complete"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_collision_retry_uses_frozen_manifest_and_preserves_successful_child(batch_env):
    env = batch_env
    await env.repository.create(ThreadCreate(
        project_id="rg", owner_id="alice", thread_id="batch_2_000", task="annotation",
        branch="review", lane="interactive", initial_message="Other intent",
        documents=(source("source1", "v0", "Other source"),),
    ))
    partial = await start(env, "batch_2")
    assert partial["scheduling_state"] == "complete_with_errors"
    assert partial["scheduled"] == 1
    assert [item["status"] for item in partial["items"]] == ["failed", "queued"]
    assert partial["items"][0]["scheduled"] is False
    successful = await env.repository.threads.find_one({"_id": "batch_2_001"})
    assert await BatchService(env.service).reconcile_pending("rg") == 0
    assert (await start(env, "batch_2"))["scheduled"] == 1
    assert env.prepared_calls == ["source1", "source2"]
    await env.repository.threads.delete_one({"_id": "batch_2_000"})
    await env.repository.items.delete_many({"thread_id": "batch_2_000"})
    retried = await env.client.post("/api/thread-batches/batch_2/retry-scheduling")
    assert retried.json()["scheduling_state"] == "complete"
    assert retried.json()["scheduled"] == 2
    assert env.prepared_calls == ["source1", "source2"]
    assert await env.repository.threads.find_one({"_id": "batch_2_001"}) == successful
    manifest = await env.db["thread_batches"].find_one({"_id": "batch_2"})
    child = await env.repository.threads.find_one({"_id": "batch_2_000"})
    assert child["work"]["prepared"] == manifest["prepared"][0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_stale_finalizer_does_not_restore_cleared_schedule_error(batch_env, monkeypatch):
    env = batch_env
    await start(env, "batch_1")
    await env.db["thread_batches"].update_one({"_id": "batch_1"}, {
        "$set": {"scheduling_state": "pending", "schedule_errors.0": "stale"},
    })
    batch_service = BatchService(env.service)
    original_states = batch_service._states
    state_reads = 0

    async def concurrent_clear(manifests, owner):
        nonlocal state_reads
        result = await original_states(manifests, owner)
        state_reads += 1
        if state_reads == 2:
            await env.db["thread_batches"].update_one({"_id": "batch_1"}, {
                "$unset": {"schedule_errors.0": ""},
                "$set": {"scheduling_state": "complete"},
            })
        return result

    with monkeypatch.context() as patch:
        patch.setattr(batch_service, "_states", concurrent_clear)
        raced = await batch_service.reconcile(await batch_service.get("batch_1", scope()))
    assert raced["scheduling_state"] == "complete"
    assert raced["scheduled"] == 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_execution_failure_does_not_change_batch_scheduling_or_retry_work(batch_env):
    env = batch_env
    await start(env, "batch_1")
    before = await env.repository.threads.find_one({"_id": "batch_1_000"})
    await env.repository.threads.update_one({"_id": "batch_1_000"}, {
        "$set": {"status": "failed", "work.last_error": "provider_failed"},
    })
    status = (await env.client.get("/api/thread-batches/batch_1")).json()
    assert status["scheduled"] == 2
    assert status["scheduling_state"] == "complete"
    assert status["items"][0]["last_error"] == "provider_failed"
    retry = await env.client.post("/api/thread-batches/batch_1/retry-scheduling")
    assert retry.json()["items"][0]["status"] == "failed"
    assert retry.json()["scheduling_state"] == "complete"
    assert env.prepared_calls == ["source1", "source2"]
    after = await env.repository.threads.find_one({"_id": "batch_1_000"})
    assert after["current_attempt_id"] == before["current_attempt_id"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_wrong_frozen_work_on_same_lane_remains_a_scheduling_collision(batch_env):
    env = batch_env
    wrong = await env.prepare(SimpleNamespace(
        document_id="source1", intent="Other intent",
        selection=CompletionSelection.model_validate(request("unused")["selection"]),
    ), scope())
    await env.service.start(ThreadCreate(
        project_id="rg", owner_id="alice", thread_id="batch_3_000", task="annotation",
        branch="review", lane="batch", initial_message="Other intent",
        documents=(wrong.document,),
    ), wrong)
    collision = await start(env, "batch_3", ["source1"])
    assert collision["scheduling_state"] == "complete_with_errors"
    assert collision["scheduled"] == 0
    assert collision["items"][0]["scheduled"] is False
    retry = await env.client.post("/api/thread-batches/batch_3/retry-scheduling")
    assert retry.json()["scheduling_state"] == "complete_with_errors"
    assert retry.json()["scheduled"] == 0
    assert await BatchService(env.service).reconcile_pending("rg") == 0
