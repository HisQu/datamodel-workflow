"""Atomic batch publication and exact owner-scoped replay on replica Mongo."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from bson import BSON
from fastapi import FastAPI, Header, HTTPException
from gta.completion import Message
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.generation.context import AnnotationInput, SourceSection
from src.datamodel_workflow.generation.engine import prepare_annotation
from src.datamodel_workflow.generation.prompts import PromptSource, bundled_annotation_prompt
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.routes.thread_batches import create_batch_router
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.batches import BatchService
from src.datamodel_workflow.threads.models import ThreadCreate, ThreadScope
from src.datamodel_workflow.threads.queue import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService

pytest_plugins = ("tests.support.mongo",)


def scope() -> ThreadScope:
    return ThreadScope(project_id="rg", owner_id="alice")


def source(document_id: str, revision: str = "v1", text: str | None = None):
    return document_reference(project_id="rg", corpus_id="rg", document_id=document_id,
                              revision=revision, text=text or f"Person {document_id}\nPlace")


def request(batch_id: str, document_ids: list[str] | None = None) -> dict[str, Any]:
    return {"batch_id": batch_id, "branch": "review", "task": "annotation",
            "document_ids": document_ids or ["source1", "source2"], "intent": "Find persons",
            "selection": {"provider": "test", "model": "test"}}


@pytest_asyncio.fixture
async def batch_env(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, AcceptanceService(disposable_mongo), policy=WorkerPolicy())
    await repository.ensure_indexes()
    await BatchService(service).ensure_indexes()
    prepared_calls: list[str] = []
    padding = [0]
    allowed_branches = {"review"}

    async def prepare(body, owner):
        prepared_calls.append(body.document_id)
        text = f"Person {body.document_id}\nPlace"
        inputs = AnnotationInput(
            document=source(body.document_id), document_text=text, intent=body.intent,
            header=SourceSection(text=f"Person {body.document_id}", start=0, end=len(text) - 6),
            subentries=(SourceSection(text="Place", start=len(text) - 5, end=len(text)),),
            snapshot=DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
            selection=body.selection, configuration_sha256="d" * 64,
            guidelines="### Kategorie: Names\n#### Label: Person", feedback_limit=0,
        )
        run = prepare_annotation(inputs, prompt_yaml=bundled_annotation_prompt(),
            source=PromptSource(repository="HisQu/Prompts", commit_sha="c" * 40,
                                path="prompts/rg_annotation_v1.yaml", scope="default"))
        if padding[0]:
            run = run.model_copy(update={"messages": (Message(role="user", content="x" * padding[0]),)})
        return run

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
                              client=client, prepared_calls=prepared_calls,
                              allowed_branches=allowed_branches, padding=padding)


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
        items = await env.repository.items.find({"thread_id": child_id}).sort("sequence", 1).to_list(3)
        assert [item["type"] for item in items] == ["user_message", "attempt"]
        assert child["pending_item"] is None and child["revision"] == 2
        assert child["work"]["ready"] is True
        assert child["work"]["prepared"] == items[1]["body"]["prepared"]
    replay = await env.client.post("/api/thread-batches", json=request("batch_1"))
    assert replay.status_code == 202 and replay.json()["batch_id"] == "batch_1"
    assert env.prepared_calls == ["source1", "source2"]
    assert (await env.client.post("/api/thread-batches", json={
        **request("batch_1"), "intent": "Other",
    })).status_code == 409
    assert (await env.client.get("/api/thread-batches/batch_1",
                                 headers={"x-test-owner": "bob"})).status_code == 404
    env.allowed_branches.clear()
    assert (await env.client.get("/api/thread-batches?branch=review")).status_code == 403
    env.allowed_branches.add("review")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_three_large_children_do_not_hit_parent_document_limit(batch_env):
    env = batch_env
    env.padding[0] = 5_800_000
    response = await env.client.post("/api/thread-batches", json=request(
        "large", ["source1", "source2", "source3"]))
    assert response.status_code == 202, response.text[:300]
    manifest = await env.db.thread_batches.find_one({"_id": "large"})
    children = [await env.repository.get(f"large_{position:03d}", scope()) for position in range(3)]
    assert sum(len(BSON.encode(child["work"]["prepared"])) for child in children) > 16 * 1024 * 1024
    assert all(len(BSON.encode(child["work"]["prepared"])) < 7 * 1024 * 1024 for child in children)
    assert len(BSON.encode(manifest)) < 100_000


@pytest.mark.integration
@pytest.mark.asyncio
async def test_child_collision_aborts_root_and_all_new_children(batch_env):
    env = batch_env
    existing = await env.repository.create(ThreadCreate(
        project_id="rg", owner_id="alice", thread_id="collision_001", task="annotation",
        branch="review", lane="interactive", initial_message="Other intent",
        documents=(source("source2", "v0", "Other source"),),
    ))
    response = await env.client.post("/api/thread-batches", json=request("collision"))
    assert response.status_code == 409
    assert await env.db.thread_batches.find_one({"_id": "collision"}) is None
    assert await env.repository.threads.find_one({"_id": "collision_000"}) is None
    assert await env.repository.items.count_documents({"thread_id": "collision_000"}) == 0
    assert await env.repository.get("collision_001", scope()) == existing


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_same_id_has_one_commit_and_idempotent_response(batch_env):
    env = batch_env
    responses = await asyncio.gather(*(
        env.client.post("/api/thread-batches", json=request("concurrent")) for _ in range(2)
    ))
    assert [response.status_code for response in responses] == [202, 202]
    assert await env.db.thread_batches.count_documents({"_id": "concurrent"}) == 1
    assert await env.repository.threads.count_documents({"_id": {"$regex": "^concurrent_"}}) == 2
    assert await env.repository.items.count_documents({"thread_id": {"$regex": "^concurrent_"}}) == 4


@pytest.mark.integration
@pytest.mark.asyncio
async def test_lost_response_after_commit_replays_without_repreparing(batch_env, monkeypatch):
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
    with pytest.raises(RuntimeError, match="response lost after commit"):
        await env.client.post("/api/thread-batches", json=request("lost_response"))
    assert await env.db.thread_batches.count_documents({"_id": "lost_response"}) == 1
    replay = await env.client.post("/api/thread-batches", json=request("lost_response"))
    assert replay.status_code == 202 and replay.json()["total"] == 2
    assert env.prepared_calls == ["source1", "source2"]
    assert await env.repository.threads.count_documents({"_id": {"$regex": "^lost_response_"}}) == 2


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
    started = asyncio.create_task(env.client.post("/api/thread-batches", json=request("paused")))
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
    with pytest.raises(RuntimeError, match="injected transaction failure"):
        await env.client.post("/api/thread-batches", json=request("broken"))
    assert await env.db.thread_batches.find_one({"_id": "broken"}) is None
    assert await env.repository.threads.count_documents({"_id": {"$regex": "^broken_"}}) == 0
    assert await original_items.count_documents({"thread_id": {"$regex": "^broken_"}}) == 0
