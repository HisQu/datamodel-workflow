"""HTTP and persisted recovery checks for the bounded thread batch contract."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.generation.context import (
    AnnotationInput,
    PromptSource,
    SourceSection,
)
from src.datamodel_workflow.generation.engine import prepare_annotation
from src.datamodel_workflow.generation.prompts import bundled_annotation_prompt
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.routes.thread_batches import create_batch_router
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.batches import BatchService
from src.datamodel_workflow.threads.models import ThreadCreate, ThreadScope
from src.datamodel_workflow.threads.queue import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService

pytest_plugins = ("tests.wp5_fixtures",)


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
    children = [{"_id": name + "_000", "branch": "review", "status": "queued"} for name in ("one", "two")]
    batch_collection = Collection(manifests)
    thread_collection = Collection(children)
    thread_collection.database["thread_batches"] = batch_collection
    repository = SimpleNamespace(threads=thread_collection)
    service = BatchService(SimpleNamespace(repository=repository))
    result = await service.list_for(ThreadScope(project_id="rg", owner_id="alice"), "review")
    assert [item["batch_id"] for item in result] == ["one", "two"]
    assert len(batch_collection.calls) == len(thread_collection.calls) == 1
    assert "prepared" not in batch_collection.calls[0][1]
    assert "work.prepared" not in thread_collection.calls[0][1]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_http_reload_recovery_scope_and_retry(disposable_wp5_db):
    repository = ThreadRepository(disposable_wp5_db)
    service = ThreadService(repository, AcceptanceService(disposable_wp5_db), policy=WorkerPolicy())
    prepared_calls: list[str] = []

    async def prepare(body, scope):
        prepared_calls.append(body.document_id)
        text = f"Person {body.document_id}\nPlace"
        inputs = AnnotationInput(
            document=document_reference(project_id=scope.project_id, corpus_id="rg",
                                        document_id=body.document_id, revision="v1", text=text),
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
        if branch != "review":
            raise HTTPException(403, "branch access denied")

    async def service_factory():
        return service

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(create_batch_router(project_id="rg", service_factory=service_factory,
                                           prepare=prepare, check_branch=check_branch))
    body = {"batch_id": "batch_1", "branch": "review", "task": "annotation",
            "document_ids": ["source1", "source2"], "intent": "Find persons",
            "selection": {"provider": "test", "model": "test"}}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        started = await client.post("/api/thread-batches", json=body)
        assert started.status_code == 202, started.text
        assert started.json()["scheduled"] == 2
        assert [item["status"] for item in started.json()["items"]] == ["queued", "queued"]
        assert prepared_calls == ["source1", "source2"]
        same = await client.post("/api/thread-batches", json=body)
        assert same.status_code == 202
        assert prepared_calls == ["source1", "source2"]
        assert (await client.post("/api/thread-batches", json={**body, "intent": "Changed"})).status_code == 409
        assert (await client.get("/api/thread-batches/batch_1", headers={"x-test-owner": "bob"})).status_code == 404
        assert (await client.get("/api/thread-batches?branch=main")).status_code == 403

        # Simulate interruption after manifest insert but before all thread jobs exist.
        await repository.threads.delete_one({"_id": "batch_1_001"})
        before = await client.get("/api/thread-batches/batch_1")
        assert before.json()["items"][1]["status"] == "scheduling"
        await disposable_wp5_db["thread_batches"].update_one({"_id": "batch_1"}, {
            "$set": {"scheduling_state": "pending"},
        })
        assert await BatchService(service).reconcile_pending("rg") == 1
        reloaded = await client.get("/api/thread-batches/batch_1")
        assert reloaded.json()["scheduled"] == 2
        assert reloaded.json()["items"][1]["status"] == "queued"
        assert prepared_calls == ["source1", "source2"]
        assert await repository.threads.count_documents({"lane": "batch"}) == 2

        # A colliding child is reported without withholding the other child;
        # repeating the same request retries only manifest materialization.
        await repository.create(ThreadCreate(
            project_id="rg", owner_id="alice", thread_id="batch_2_000", task="annotation",
            branch="review", lane="interactive", initial_message="Other intent",
            documents=(document_reference(project_id="rg", corpus_id="rg", document_id="source1",
                                          revision="v0", text="Other source"),),
        ))
        second = {**body, "batch_id": "batch_2"}
        partial = await client.post("/api/thread-batches", json=second)
        assert partial.status_code == 202
        assert partial.json()["scheduling_state"] == "complete_with_errors"
        assert [item["status"] for item in partial.json()["items"]] == ["failed", "queued"]
        assert partial.json()["items"][0]["last_error"]
        await repository.threads.delete_one({"_id": "batch_2_000"})
        await repository.items.delete_many({"thread_id": "batch_2_000"})
        retried = await client.post("/api/thread-batches", json=second)
        assert retried.json()["scheduling_state"] == "complete"
        assert [item["status"] for item in retried.json()["items"]] == ["queued", "queued"]
        assert prepared_calls == ["source1", "source2", "source1", "source2"]
