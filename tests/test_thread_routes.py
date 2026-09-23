"""HTTP review path on a disposable Mongo database with a GTA test provider."""

from __future__ import annotations

import asyncio

import pytest
import pytest_asyncio
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.generation.context import (
    AnnotationInput,
    CompletionSelection,
    PromptSource,
    SourceSection,
)
from src.datamodel_workflow.generation.engine import prepare_annotation
from src.datamodel_workflow.generation.examples import (
    document_vector_id,
    select_examples,
)
from src.datamodel_workflow.generation.prompts import bundled_annotation_prompt
from src.datamodel_workflow.generation_runtime import AnnotationExecutor
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.routes.threads import StartAnnotation, create_thread_router
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.models import AcceptedScope, ThreadScope
from src.datamodel_workflow.threads.queue import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService, prepared_run
from src.datamodel_workflow.threads.worker import ThreadWorker

pytest_plugins = ("tests.wp5_fixtures",)
POLICY = WorkerPolicy(poll_seconds=0.01)
SNAPSHOT = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)
PROMPT = PromptSource(
    repository="HisQu/Prompts",
    commit_sha="c" * 40,
    path="prompts/rg_annotation_v1.yaml",
    scope="default",
)


@pytest_asyncio.fixture
async def http_workflow(disposable_wp5_db):
    repository = ThreadRepository(disposable_wp5_db)
    acceptance = AcceptanceService(disposable_wp5_db)
    service = ThreadService(repository, acceptance, policy=POLICY)
    await acceptance.ensure_indexes()
    prepared_count = []

    async def prepare(body: StartAnnotation, scope: ThreadScope):
        prepared_count.append(body.thread_id)
        header = "😀 Abardus"
        subentry = "Roma"
        text = f"{header}\n{subentry}"
        inputs = AnnotationInput(
            document=document_reference(
                project_id=scope.project_id,
                corpus_id="rg",
                document_id=body.document_id,
                revision="source-v1",
                text=text,
            ),
            document_text=text,
            intent=body.intent,
            header=SourceSection(text=header, start=0, end=len(header)),
            subentries=(
                SourceSection(text=subentry, start=len(header) + 1, end=len(text)),
            ),
            snapshot=SNAPSHOT,
            selection=body.selection,
            configuration_sha256="d" * 64,
            guidelines="### Kategorie: Names\n#### Label: Person\n#### Label: Place",
            feedback_limit=0,
        )
        return prepare_annotation(
            inputs, prompt_yaml=bundled_annotation_prompt(), source=PROMPT
        )

    async def check_branch(branch: str):
        if branch not in {"main", "review"}:
            raise HTTPException(403, "branch access denied")

    async def service_factory():
        return service

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_thread_router(
            project_id="rg",
            service_factory=service_factory,
            prepare=prepare,
            check_branch=check_branch,
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client, service, disposable_wp5_db, prepared_count


def start_payload(thread_id="t1", branch="main"):
    return {
        "thread_id": thread_id,
        "document_id": "source-1",
        "branch": branch,
        "intent": "Find the named people and places",
        "selection": {"provider": "test", "model": "test"},
    }


async def run_worker(service):
    worker = ThreadWorker(
        service.queue,
        AnnotationExecutor(1),
        policy=POLICY,
        acceptance=service.acceptance,
    )
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_preview_worker_edit_accept_replay_and_scope(http_workflow):
    client, service, database, prepared_count = http_workflow
    preview = await client.post("/api/threads/preview", json=start_payload())
    assert preview.status_code == 200, preview.text
    assert "Find the named people" in preview.json()["messages"][1]["content"]
    assert await database.threads.count_documents({}) == 0
    assert await database.thread_items.count_documents({}) == 0

    created = await client.post("/api/threads", json=start_payload())
    assert created.status_code == 202, created.text
    assert created.json()["status"] == "queued"
    assert "work" not in created.json()
    await run_worker(service)
    status = (await client.get("/api/threads/t1")).json()
    assert status["status"] == "needs_review"
    assert prepared_count == ["t1", "t1"]
    assert await database.accepted_results.count_documents({}) == 0

    bad = {"header": [{"type": "Person", "value": "Missing"}], "subentries": [[]]}
    edited = await client.put(
        "/api/threads/t1/draft",
        json={"expected_revision": status["revision"], "draft": bad},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["status"] == "needs_input"
    invalid_accept = await client.post(
        "/api/threads/t1/accept",
        json={
            "operation_id": "invalid-op",
            "draft_item_id": edited.json()["current_draft"]["item_id"],
            "draft_revision": edited.json()["current_draft"]["revision"],
            "expected_accepted_revision": 0,
        },
    )
    assert invalid_accept.status_code == 409, invalid_accept.text
    good = {
        "header": [{"type": "Person", "value": "Abardus"}],
        "subentries": [[{"type": "Place", "value": "Roma"}]],
    }
    edited = await client.put(
        "/api/threads/t1/draft",
        json={"expected_revision": edited.json()["revision"], "draft": good},
    )
    assert edited.status_code == 200, edited.text
    current = edited.json()
    assert current["status"] == "needs_review"
    assert current["current_draft"]["revision"] == 3
    request = {
        "operation_id": "accept-once",
        "draft_item_id": current["current_draft"]["item_id"],
        "draft_revision": 3,
        "expected_accepted_revision": 0,
    }
    accepted = await client.post("/api/threads/t1/accept", json=request)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["accepted_revision"] == 1
    replay = await client.post("/api/threads/t1/accept", json=request)
    assert replay.status_code == 200
    assert replay.json() == accepted.json()
    scope = AcceptedScope(
        project_id="rg",
        branch="main",
        task="annotation",
        snapshot_sha256=SNAPSHOT.closure_sha256,
        document=prepared_run(
            (
                await service.repository.get(
                    "t1", ThreadScope(project_id="rg", owner_id="alice")
                )
            )["work"]["prepared"]
        ).document,
    )
    result = await service.acceptance.accepted_only(scope)
    assert result and result["revision"] == 1
    assert result["content"]["report"]["valid"] is True
    assert result["content"]["section_spans"] == [[0, 9], [10, 14]]
    assert result["content"]["draft"]["header"][0]["value"] == "Abardus"
    assert (
        await client.get("/api/threads/t1", headers={"x-test-owner": "bob"})
    ).status_code == 404
    assert (
        await client.get("/api/threads/t1/items", headers={"x-test-owner": "bob"})
    ).status_code == 404
    assert (
        await client.get("/api/threads", headers={"x-test-owner": "bob"})
    ).json() == []
    assert (
        await client.post("/api/threads/preview", json=start_payload(branch="private"))
    ).status_code == 403


@pytest.mark.integration
@pytest.mark.asyncio
async def test_copy_retains_pins_and_review_state_then_stale_cancel_retry(
    http_workflow,
):
    client, service, _, _ = http_workflow
    started = await client.post("/api/threads", json=start_payload("origin"))
    assert started.status_code == 202, started.text
    await run_worker(service)
    original = (await client.get("/api/threads/origin")).json()
    copied = await client.post(
        "/api/threads/origin/copy", json={"new_thread_id": "copy", "branch": "review"}
    )
    assert copied.status_code == 200, copied.text
    clone = copied.json()
    assert clone["branch"] == "review"
    assert clone["status"] == "needs_review"
    assert clone["current_draft"]["revision"] == 1
    assert "work" not in clone
    origin_stored = await service.repository.get(
        "origin", ThreadScope(project_id="rg", owner_id="alice")
    )
    copy_stored = await service.repository.get(
        "copy", ThreadScope(project_id="rg", owner_id="alice")
    )
    assert copy_stored["work"]["prepared"] == origin_stored["work"]["prepared"]
    assert (
        copy_stored["current_draft"]["revision"]
        == original["current_draft"]["revision"]
    )
    assert (
        await client.post(
            "/api/threads/copy/retry", json={"expected_revision": clone["revision"] - 1}
        )
    ).status_code == 409
    cancelled = await client.post(
        "/api/threads/copy/cancel", json={"expected_revision": clone["revision"]}
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert (
        await client.post(
            "/api/threads/copy/retry",
            json={"expected_revision": cancelled.json()["revision"]},
        )
    ).status_code == 409


@pytest.mark.integration
@pytest.mark.asyncio
async def test_explicit_retry_then_cancel_prevents_second_execution(http_workflow):
    client, service, database, _ = http_workflow
    assert (
        await client.post("/api/threads", json=start_payload("retry"))
    ).status_code == 202
    await run_worker(service)
    before = (await client.get("/api/threads/retry")).json()
    assert before["status"] == "needs_review"
    retried = await client.post(
        "/api/threads/retry/retry", json={"expected_revision": before["revision"]}
    )
    assert retried.status_code == 202, retried.text
    assert retried.json()["status"] == "queued"
    assert (
        await client.post(
            "/api/threads/retry/retry", json={"expected_revision": before["revision"]}
        )
    ).status_code == 409
    cancelled = await client.post(
        "/api/threads/retry/cancel",
        json={"expected_revision": retried.json()["revision"]},
    )
    assert cancelled.status_code == 200, cancelled.text
    await run_worker(service)
    assert (await client.get("/api/threads/retry")).json()["status"] == "cancelled"
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "retry", "type": "draft"}
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_copy_of_invalid_draft_retains_invalid_review_report(http_workflow):
    client, service, database, _ = http_workflow
    assert (
        await client.post("/api/threads", json=start_payload("invalid"))
    ).status_code == 202
    await run_worker(service)
    current = (await client.get("/api/threads/invalid")).json()
    invalid = {"header": [{"type": "Person", "value": "Missing"}], "subentries": [[]]}
    edited = await client.put(
        "/api/threads/invalid/draft",
        json={"expected_revision": current["revision"], "draft": invalid},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["status"] == "needs_input"
    copied = await client.post(
        "/api/threads/invalid/copy",
        json={"new_thread_id": "invalid-copy", "branch": "review"},
    )
    assert copied.status_code == 200, copied.text
    assert copied.json()["status"] == "needs_input"
    stored = await database.thread_items.find_one(
        {"thread_id": "invalid-copy", "type": "draft"}
    )
    assert stored["body"]["content"]["report"]["valid"] is False
    assert stored["body"]["content"]["copied_from"] == "invalid"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_accepted_worker_output_becomes_renderable_exact_example(http_workflow):
    client, service, _, _ = http_workflow
    assert (
        await client.post("/api/threads", json=start_payload("example"))
    ).status_code == 202
    await run_worker(service)
    thread = (await client.get("/api/threads/example")).json()
    assert thread["status"] == "needs_review"
    result = await client.post(
        "/api/threads/example/accept",
        json={
            "operation_id": "use-as-example",
            "draft_item_id": thread["current_draft"]["item_id"],
            "draft_revision": 1,
            "expected_accepted_revision": 0,
        },
    )
    assert result.status_code == 200, result.text
    source = "😀 Abardus\nRoma"
    accepted_doc = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="source-1",
        revision="source-v1",
        text=source,
    )
    query_text = "😀 Adalbertus\nRoma"
    query = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="source-2",
        revision="source-v1",
        text=query_text,
    )

    class Ranker:
        def similar(self, query_id, query_text_sha256, eligible, limit):
            assert eligible == {
                document_vector_id(accepted_doc): accepted_doc.text_sha256
            }
            return type(
                "Ranked",
                (),
                {
                    "hits": (
                        type(
                            "Hit",
                            (),
                            {
                                "document_id": document_vector_id(accepted_doc),
                                "score": 0.9,
                            },
                        )(),
                    ),
                    "reason": None,
                },
            )()

    async def current_loader(eligible):
        assert eligible == [accepted_doc]
        return {accepted_doc: source}

    selection = await select_examples(
        accepted=service.acceptance,
        ranker=Ranker(),
        current_loader=current_loader,
        query=query,
        query_text=query_text,
        branch="main",
        task="annotation",
        snapshot_sha256=SNAPSHOT.closure_sha256,
    )
    assert len(selection.examples) == 1
    assert selection.examples[0].accepted_output["section_spans"] == [[0, 9], [10, 14]]
    query_header = "😀 Adalbertus"
    prepared = prepare_annotation(
        AnnotationInput(
            document=query,
            document_text=query_text,
            intent="Find names",
            header=SourceSection(text=query_header, start=0, end=len(query_header)),
            subentries=(
                SourceSection(
                    text="Roma", start=len(query_header) + 1, end=len(query_text)
                ),
            ),
            snapshot=SNAPSHOT,
            selection=CompletionSelection(provider="test", model="test"),
            configuration_sha256="d" * 64,
            guidelines="#### Label: Person\n#### Label: Place",
            examples=selection.examples,
        ),
        prompt_yaml=bundled_annotation_prompt(),
        source=PROMPT,
    )
    assert 'Header: "😀 Abardus"' in prepared.messages[1].content
    assert "--- ANNOTATION EXAMPLE 1 ---" in prepared.messages[1].content
    assert prepared.example_documents == (accepted_doc,)
