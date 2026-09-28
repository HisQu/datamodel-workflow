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
from src.datamodel_workflow.extraction.candidate import prepare_candidate
from src.datamodel_workflow.extraction.prepared import prepare_extraction
from src.datamodel_workflow.generation.context import AnnotationInput, SourceSection
from src.datamodel_workflow.generation.engine import prepare_annotation
from src.datamodel_workflow.generation.prompts import PromptSource, bundled_annotation_prompt
from src.datamodel_workflow.generation.stages.modelling import SourceDocument
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.routes.thread_batches import create_batch_router
from src.datamodel_workflow.runtime.generation import WorkflowExecutor
from src.datamodel_workflow.text_references import document_reference, segment_reference
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.batches import BatchService
from src.datamodel_workflow.threads.models import ModellingDraftRef, ThreadCreate, ThreadScope
from src.datamodel_workflow.threads.config import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService
from src.datamodel_workflow.threads.worker import ThreadWorker
from tests.support.extraction import PROMPT, SOURCE, extraction_contract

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
    draft = ModellingDraftRef(model_thread_id="model", draft_item_id="draft", draft_revision=1)
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT,
        contract=extraction_contract(), model_draft=draft,
    )
    candidate_calls: list[str] = []
    extraction_calls: list[str] = []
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

    async def saved_candidate(_service, owner, selected_draft, branch):
        assert owner == scope() and selected_draft == draft and branch == "review"
        candidate_calls.append(branch)
        return candidate

    async def prepare_extraction_item(owner, selected_candidate, document_id, intent, selection):
        assert owner == scope() and selected_candidate == candidate
        extraction_calls.append(document_id)
        text = f"Person {document_id}"
        document = source(document_id, text=text)
        item_source = SourceDocument(
            source_id=document_id, document=document, text=text,
            segments=(segment_reference(
                document=document, segment_id="whole", text=text,
                start=0, end=len(text),
            ),),
        )
        return prepare_extraction(
            candidate, source=item_source, intent=intent, selection=selection,
        )

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(create_batch_router(project_id="rg", service_factory=service_factory,
                                           prepare=prepare, check_branch=check_branch,
                                           saved_candidate=saved_candidate,
                                           prepare_extraction=prepare_extraction_item))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield SimpleNamespace(db=disposable_mongo, repository=repository, service=service,
                              client=client, prepared_calls=prepared_calls,
                              allowed_branches=allowed_branches, padding=padding,
                              draft=draft, candidate=candidate,
                              candidate_calls=candidate_calls,
                              extraction_calls=extraction_calls)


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
async def test_extraction_batch_reuses_frozen_draft_candidate_and_worker(batch_env):
    env = batch_env
    body = {
        **request("extract_1"), "task": "extraction",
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
        assert child["task"] == "extraction" and child["lane"] == "batch"
        assert child["model_draft"] == env.draft.model_dump(mode="json")
        prepared = child["work"]["prepared"]
        assert prepared["kind"] == "extraction"
        assert prepared["source"]["document"]["document_id"] == document_id
        assert prepared["candidate"]["candidate_sha256"] == env.candidate.candidate_sha256

    replay = await env.client.post("/api/thread-batches", json=body)
    assert replay.status_code == 202
    assert env.candidate_calls == ["review"] and len(env.extraction_calls) == 2
    await ThreadWorker(
        env.service.queue, WorkflowExecutor(1),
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
        **request("extract_wrong"), "task": "extraction",
        "model_draft": env.draft.model_dump(mode="json"),
        "candidate_sha256": "0" * 64,
    }
    rejected = await env.client.post("/api/thread-batches", json=body)
    assert rejected.status_code in {400, 409, 422}
    assert await env.db.thread_batches.find_one({"_id": "extract_wrong"}) is None
    assert await env.repository.threads.find_one({"_id": "extract_wrong_000"}) is None
    assert env.extraction_calls == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_batch_child_failure_does_not_replay_sibling(batch_env):
    env = batch_env
    body = {
        **request("extract_partial"), "task": "extraction",
        "model_draft": env.draft.model_dump(mode="json"),
        "candidate_sha256": env.candidate.candidate_sha256,
    }
    started = await env.client.post("/api/thread-batches", json=body)
    assert started.status_code == 202
    calls: list[str] = []

    async def execute(prepared, context):
        document_id = prepared["source"]["document"]["document_id"]
        calls.append(document_id)
        assert context.owner_id == "alice"
        if document_id == "source1":
            raise RuntimeError("injected failure")
        return {"kind": "extraction", "status": "needs_review"}, False

    worker = ThreadWorker(
        env.service.queue, execute, policy=WorkerPolicy(poll_seconds=0.01),
    )
    await worker.run(stop=asyncio.Event(), until_idle=True)
    result = (await env.client.get("/api/thread-batches/extract_partial")).json()
    assert result["finished"] == 2
    assert [(item["document_id"], item["status"]) for item in result["items"]] == [
        ("source1", "failed"), ("source2", "needs_input"),
    ]
    assert sorted(calls) == ["source1", "source2"]
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert sorted(calls) == ["source1", "source2"]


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
