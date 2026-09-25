"""The draft pilot accepts only saved owner intent and a server candidate."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.connections.models import ConnectionUnavailable
from src.datamodel_workflow.corpus.config import CorpusPolicy
from src.datamodel_workflow.extraction.candidate import prepare_candidate
from src.datamodel_workflow.extraction.prepared import prepare_extraction
from src.datamodel_workflow.generation.context import CompletionSelection
from src.datamodel_workflow.routes.thread_contracts import thread_scope_dependency
from src.datamodel_workflow.routes.thread_extraction import create_extraction_router
from src.datamodel_workflow.runtime.inputs import source_document
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.models import ThreadCreate, ThreadScope
from src.datamodel_workflow.threads.queue import WorkerPolicy
from src.datamodel_workflow.threads.prepared import prepared_run
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService
from src.datamodel_workflow.threads.worker import ThreadWorker
from tests.support.extraction import PROMPT, SOURCE, extraction_contract, extraction_source

pytest_plugins = ("tests.support.mongo",)
SCOPE = ThreadScope(project_id="test", owner_id="reviewer")
SELECTION = {"provider": "test", "model": "test"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_revoked_connection_allows_new_extraction_attempt_without_draft(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract(),
    )
    source = extraction_source()
    thread = await repository.create(ThreadCreate(
        **SCOPE.model_dump(), thread_id="revoked-extraction", task="extraction",
        branch="main", documents=(source.document,), initial_message="Extract people.",
        initial_status="needs_input",
    ))

    async def prepare_run(_scope, selected, _document_id, intent, selection):
        return prepare_extraction(selected, source=source, intent=intent, selection=selection)

    async def service_factory():
        return service

    async def check_branch(_branch):
        return None

    async def candidate_factory(_scope):
        return candidate

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reviewer"}
    app.include_router(create_extraction_router(
        scope=thread_scope_dependency(
            project_id="test", corpus_policy=CorpusPolicy(read_user_ids=("reviewer",)),
        ), service_factory=service_factory, check_branch=check_branch,
        candidate_factory=candidate_factory, prepare_run=prepare_run,
    ), prefix="/api/threads")
    body = {
        "expected_revision": thread["revision"], "document_id": "record-1",
        "intent_item_id": "revoked-extraction:initial",
        "candidate_sha256": candidate.candidate_sha256,
        "selection": {"provider": "openai", "model": "same-model", "connection_id": "revoked-key"},
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post("/api/threads/revoked-extraction/extract", json=body)
        assert first.status_code == 202, first.text
        old_attempt = first.json()["thread"]["current_attempt_id"]
        claimed = await service.queue.claim()
        assert claimed is not None

        async def unavailable(_payload, _owner):
            raise ConnectionUnavailable("connection_unavailable")

        await ThreadWorker(service.queue, unavailable, policy=service.policy)._execute(claimed)
        failed = await repository.get("revoked-extraction", SCOPE)
        assert failed["status"] == "needs_input" and failed["current_draft"] is None
        assert failed["work"]["last_error"] == "connection_unavailable"
        second = await client.post("/api/threads/revoked-extraction/extract", json={
            **body, "expected_revision": failed["revision"], "selection": SELECTION,
        })
        assert second.status_code == 202, second.text
        assert second.json()["thread"]["current_attempt_id"] != old_attempt
    attempts = await disposable_mongo.thread_items.find({
        "thread_id": "revoked-extraction", "type": "attempt",
    }).to_list(None)
    assert len(attempts) == 2
    assert {item["body"]["connection_id"] for item in attempts} == {"revoked-key", "installation"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_route_pins_owner_candidate_and_reviews_only_draft(disposable_mongo):
    repository = ThreadRepository(disposable_mongo)
    service = ThreadService(repository, object(), policy=WorkerPolicy())
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract(),
    )
    source = extraction_source()
    thread = await repository.create(ThreadCreate(
        **SCOPE.model_dump(), thread_id="pilot", task="extraction", branch="main",
        documents=(source.document,), initial_message="Extract named people.",
        initial_status="needs_input",
    ))
    calls: list[str] = []
    changed_source = False

    async def identity(x_test_owner: str = Header("reviewer")) -> dict[str, Any]:
        return {"_id": x_test_owner}

    async def candidate_factory(_scope: ThreadScope):
        calls.append("candidate")
        return candidate

    async def prepare_run(
        _scope: ThreadScope, selected, document_id: str, intent: str,
        selection: CompletionSelection,
    ):
        nonlocal changed_source
        assert document_id == source.document.document_id
        assert selected is candidate
        selected_source = source
        if changed_source:
            revised = document_reference(
                project_id="test", corpus_id="records", document_id="record-1",
                revision="2", text=source.text,
            )
            selected_source = source_document(revised, (source.text,))
        return prepare_extraction(
            selected, source=selected_source, intent=intent, selection=selection,
        )

    async def service_factory() -> ThreadService:
        calls.append("service")
        return service

    async def check_branch(branch: str) -> None:
        assert branch == "main"

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = identity
    app.include_router(create_extraction_router(
        scope=thread_scope_dependency(
            project_id="test", corpus_policy=CorpusPolicy(read_user_ids=("reviewer",)),
        ), service_factory=service_factory, check_branch=check_branch,
        candidate_factory=candidate_factory, prepare_run=prepare_run,
    ), prefix="/api/threads")
    body = {
        "expected_revision": thread["revision"], "document_id": "record-1",
        "intent_item_id": "pilot:initial", "candidate_sha256": candidate.candidate_sha256,
        "selection": SELECTION,
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        denied = await client.get("/api/threads/extraction-candidate", headers={"x-test-owner": "stranger"})
        assert denied.status_code == 403 and calls == []
        summary = await client.get("/api/threads/extraction-candidate")
        assert summary.status_code == 200
        assert summary.json()["candidate_sha256"] == candidate.candidate_sha256
        assert summary.json()["authority"] == "draft"
        assert summary.json()["cq_count"] == 1
        forged = await client.post("/api/threads/pilot/extract", json={
            **body, "candidate_sha256": "0" * 64,
        })
        assert forged.status_code == 409
        foreign = await client.post("/api/threads/pilot/extract", json=body,
                                    headers={"x-test-owner": "stranger"})
        assert foreign.status_code == 403
        changed_source = True
        assert (await client.post("/api/threads/pilot/extract", json=body)).status_code == 409
        changed_source = False
        queued = await client.post("/api/threads/pilot/extract", json=body)
        assert queued.status_code == 202, queued.text
        assert queued.json()["thread"]["status"] == "queued"
        assert queued.json()["release_authorized"] is False
        assert (await client.post("/api/threads/pilot/extract", json=body)).status_code == 409

        stored = await repository.get("pilot", SCOPE)
        attempt = await repository.items.find_one({
            "thread_id": "pilot", "item_id": stored["current_attempt_id"],
        })
        assert attempt["body"]["intent_item_ids"] == ["pilot:initial"]
        assert attempt["body"]["documents"] == [source.document.model_dump(mode="json")]
        claimed = await service.queue.claim()
        assert claimed is not None
        assert await service.queue.finish(claimed, {
            "kind": "extraction", "candidate_sha256": candidate.candidate_sha256,
            "run_input_sha256": prepared_run(claimed["work"]["prepared"]).input_sha256,
            "report": {"valid": True},
        }, valid=True)
        pending = await repository.get("pilot", SCOPE)
        review = {
            "expected_revision": pending["revision"],
            "draft_item_id": pending["current_draft"]["item_id"],
            "draft_revision": 1, "decision": "changes_requested",
        }
        reviewed = await client.post("/api/threads/pilot/extraction-review", json=review)
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["thread"]["status"] == "needs_input"
        assert reviewed.json()["authority"] == "draft"
        assert reviewed.json()["release_authorized"] is False
        assert (await client.post("/api/threads/pilot/extraction-review", json=review)).status_code == 409
        old_draft_id = review["draft_item_id"]
        assert (await client.post("/api/threads/pilot/extract", json={
            **body, "expected_revision": reviewed.json()["thread"]["revision"],
        })).status_code == 422
        correction = await repository.add_message(
            "pilot", SCOPE, "Extract people and their roles.",
            reviewed.json()["thread"]["revision"], item_id="correction-1",
        )
        current = await repository.get("pilot", SCOPE)
        next_run = await client.post("/api/threads/pilot/extract", json={
            **body, "expected_revision": current["revision"],
            "intent_item_id": correction["item_id"],
        })
        assert next_run.status_code == 202, next_run.text
        next_thread = next_run.json()["thread"]
        assert next_thread["current_attempt_id"] != stored["current_attempt_id"]
        old_draft = await repository.items.find_one({"thread_id": "pilot", "item_id": old_draft_id})
        assert old_draft["body"]["content"]["candidate_sha256"] == candidate.candidate_sha256
        next_attempt = await repository.items.find_one({
            "thread_id": "pilot", "item_id": next_thread["current_attempt_id"],
        })
        assert next_attempt["body"]["intent_item_ids"] == ["correction-1"]
        assert next_attempt["body"]["prepared"]["intent"] == "Extract people and their roles."
        claimed = await service.queue.claim()
        assert claimed is not None
        assert await service.queue.finish(claimed, {
            "kind": "extraction", "candidate_sha256": candidate.candidate_sha256,
            "run_input_sha256": prepared_run(claimed["work"]["prepared"]).input_sha256,
            "report": {"valid": True},
        }, valid=True)
        revised = await repository.get("pilot", SCOPE)
        final_review = await client.post("/api/threads/pilot/extraction-review", json={
            "expected_revision": revised["revision"],
            "draft_item_id": revised["current_draft"]["item_id"],
            "draft_revision": 1, "decision": "reviewed",
        })
        assert final_review.status_code == 200, final_review.text
        assert final_review.json()["thread"]["status"] == "accepted"
    receipt = await repository.items.find_one({"thread_id": "pilot", "type": "extraction_review"})
    assert receipt["body"]["release_authorized"] is False
    assert await disposable_mongo.accepted_results.count_documents({}) == 0


@pytest.mark.asyncio
async def test_unconfigured_candidate_is_actionable_conflict():
    async def candidate_factory(_scope: ThreadScope):
        raise HTTPException(409, "Configure the Core snapshot and extraction prompt")

    app = FastAPI()
    app.include_router(create_extraction_router(
        scope=lambda: SCOPE, service_factory=lambda: None,
        check_branch=lambda _branch: None, candidate_factory=candidate_factory,
        prepare_run=lambda *_args: None,
    ), prefix="/api/threads")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/threads/extraction-candidate")
    assert response.status_code == 409
