"""HTTP review path on a disposable Mongo database with a GTA test provider."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
from datamodel_workflow.routes.thread_dependencies import ThreadPreparations
from datamodel_workflow.routes.thread_dependencies import ThreadServices
from datamodel_workflow.routes.thread_dependencies import ThreadSources

from datetime import UTC, datetime, timedelta

import pytest
from datamodel_workflow.core.errors import ResourceNotFound
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.generation.context import (
    AnnotationInput,
    CompletionSelection,
    SourceSection,
)
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.examples import (
    ExampleSelectionRequest,
    document_vector_id,
    select_examples,
)
from datamodel_workflow.generation.prompts import bundled_annotation_prompt
from datamodel_workflow.runtime.generation import WorkflowExecutor
from datamodel_workflow.connections.models import CreateConnection
from datamodel_workflow.connections.secrets import ConnectionKeyring
from datamodel_workflow.connections.service import ConnectionService
from datamodel_workflow.runtime.inputs import load_thread_references
from datamodel_workflow.threads.commands import StartAnnotation
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.service import ThreadService
from datamodel_workflow.threads.worker import ThreadWorker
from tests.support.annotation_routes import POLICY, PROMPT, SNAPSHOT, WORKFLOW

pytest_plugins = ("tests.support.mongo", "tests.support.annotation_routes")


def start_payload(thread_id="t1", branch="main"):
    return {
        "thread_id": thread_id,
        "document_id": "source-1",
        "branch": branch,
        "intent": "Find the named people and places",
        "selection": {"provider": "test", "model": "test"},
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_revoked_connection_allows_new_annotation_selection_with_attempt_history(
    http_workflow,
):
    client, service, database, _ = http_workflow
    connections = ConnectionService(
        database.dmw_api_connections,
        keyring=ConnectionKeyring(active="v1", keys={"v1": b"a" * 32}),
    )
    personal = await connections.create(
        "alice",
        CreateConnection(
            provider="openai",
            label="Revoked test key",
            api_key="private-fixture",
        ),
    )
    saved = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "revoked-annotation",
            "branch": "main",
            "task": "annotation",
            "document_ids": ["source-1"],
            "intent": "Find people",
        },
    )
    assert saved.status_code == 201, saved.text
    first = await client.post(
        "/api/threads/revoked-annotation/run",
        json={
            "expected_revision": saved.json()["revision"],
            "target_document_id": "source-1",
            "selection": {
                "provider": "openai",
                "model": "same-model",
                "connection_id": personal.id,
            },
        },
    )
    assert first.status_code == 202, first.text
    old_attempt = first.json()["current_attempt_id"]
    assert await connections.revoke("alice", personal.id)
    claimed = await service.queue.claim()
    assert claimed is not None

    provider_calls = []

    async def unavailable(_payload, context):
        await connections.credentials(context.owner_id, personal.id, "openai")
        provider_calls.append("provider-dispatch")
        raise AssertionError("revoked key reached provider dispatch")

    await ThreadWorker(service.queue, unavailable, policy=service.policy)._execute(
        claimed
    )
    failed = (await client.get("/api/threads/revoked-annotation")).json()
    assert failed["status"] == "needs_input" and failed["current_draft"] is None
    assert failed["last_error"] == "connection_unavailable"
    assert provider_calls == []
    note = await client.post(
        "/api/threads/revoked-annotation/messages",
        json={
            "expected_revision": failed["revision"],
            "message_id": "new-guidance",
            "text": "Also include the witness.",
        },
    )
    assert note.status_code == 200, note.text
    second = await client.post(
        "/api/threads/revoked-annotation/run",
        json={
            "expected_revision": note.json()["revision"],
            "target_document_id": "source-1",
            "selection": {
                "provider": "test",
                "model": "test",
                "connection_id": "installation",
            },
        },
    )
    assert second.status_code == 202, second.text
    assert second.json()["current_attempt_id"] != old_attempt
    attempts = await database.thread_items.find(
        {
            "thread_id": "revoked-annotation",
            "type": "attempt",
        }
    ).to_list(None)
    assert len(attempts) == 2
    assert {item["body"]["connection_id"] for item in attempts} == {
        personal.id,
        "installation",
    }
    latest = next(
        item
        for item in attempts
        if item["item_id"] == second.json()["current_attempt_id"]
    )
    assert latest["body"]["intent_item_ids"] == [
        "revoked-annotation:initial",
        "new-guidance",
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_source_free_intent_uses_real_runtime_loader(disposable_mongo):
    service = ThreadService(
        ThreadRepository(disposable_mongo),
        AcceptanceService(disposable_mongo, bounded_executor=run_bounded),
        policy=POLICY,
    )
    settings = ApplicationSettings()
    with pytest.raises(HTTPException) as denied:
        await load_thread_references(
            [], ThreadScope(project_id="foreign", owner_id="alice"), settings
        )
    assert denied.value.status_code == 403

    async def authorized():
        return {"_id": "alice"}

    async def check_branch(branch: str):
        assert branch == "main"

    async def documents(ids: list[str], owner: ThreadScope):
        return await load_thread_references(ids, owner, settings)

    async def service_factory():
        return service

    async def unused_preparation(body: StartAnnotation, scope: ThreadScope):
        raise AssertionError("source-free intent must not prepare a generation run")

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_thread_router(
            project_id="rg",
            services=ThreadServices(
                service_factory=service_factory, check_branch=check_branch
            ),
            preparations=ThreadPreparations(annotation=unused_preparation),
            sources=ThreadSources(corpus_id="rg", load_documents=documents),
        )
    )
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        created = await client.post(
            "/api/threads/intents",
            json={
                "thread_id": "source-free",
                "task": "datamodel",
                "branch": "main",
                "document_ids": [],
                "intent": "Discuss the model before selecting sources.",
            },
        )
        assert created.status_code == 201, created.text
        assert created.json()["documents"] == []
        emptied = await client.put(
            "/api/threads/source-free/documents",
            json={
                "expected_revision": created.json()["revision"],
                "document_ids": [],
            },
        )
        assert emptied.status_code == 200, emptied.text
        await service.repository.create(
            ThreadCreate(
                project_id="rg",
                owner_id="alice",
                thread_id="unlink-all",
                task="datamodel",
                branch="main",
                initial_message="Discuss this source.",
                documents=(
                    document_reference(
                        project_id="rg",
                        corpus_id="rg",
                        document_id="s1",
                        revision="v1",
                        text="source",
                    ),
                ),
                initial_status="needs_input",
            )
        )
        unlinked = await client.put(
            "/api/threads/unlink-all/documents",
            json={
                "expected_revision": 1,
                "document_ids": [],
            },
        )
        assert unlinked.status_code == 200, unlinked.text
        assert unlinked.json()["documents"] == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_scoped_cq_discovery_filters_before_page_limits(http_workflow):
    client, service, database, _ = http_workflow
    alice = ThreadScope(project_id="rg", owner_id="alice")
    bob = ThreadScope(project_id="rg", owner_id="bob")
    source = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="source-1",
        revision="source-v1",
        text="source text",
    )
    for thread_id, owner, task, branch in (
        ("model-old", alice, "datamodel", "main"),
        ("annotation", alice, "annotation", "main"),
        ("model-new", alice, "datamodel", "main"),
        ("annotation-new", alice, "annotation", "main"),
        ("model-review", alice, "datamodel", "review"),
        ("model-bob", bob, "datamodel", "main"),
    ):
        await service.repository.create(
            ThreadCreate(
                **owner.model_dump(),
                thread_id=thread_id,
                task=task,
                branch=branch,
                documents=() if task == "datamodel" else (source,),
                initial_message=f"Question for {thread_id}",
                initial_status="needs_input",
            )
        )

    params = {"branch": "main", "task": "datamodel", "limit": 1}
    first = await client.get("/api/threads", params=params)
    assert first.status_code == 200
    assert [row["_id"] for row in first.json()] == ["model-new"]
    next_page = await client.get(
        "/api/threads",
        params={
            **params,
            "after": first.json()[-1]["_id"],
        },
    )
    assert [row["_id"] for row in next_page.json()] == ["model-old"]
    assert (
        await client.get(
            "/api/threads",
            params={
                **params,
                "after": "annotation-new",
            },
        )
    ).status_code == 404
    assert [
        row["_id"]
        for row in (
            await client.get(
                "/api/threads",
                params={
                    "branch": "main",
                    "limit": 2,
                },
            )
        ).json()
    ] == ["annotation-new", "model-new"]
    assert [
        row["_id"]
        for row in (
            await client.get(
                "/api/threads",
                params={
                    "task": "datamodel",
                    "branch": "main",
                },
                headers={"x-test-owner": "bob"},
            )
        ).json()
    ] == ["model-bob"]

    records = [
        service.repository.item_document(
            "model-old",
            f"cq-{sequence}",
            sequence,
            kind,
            {"text": "Later context"}
            if kind == "user_message"
            else {
                "request": {
                    "operation_id": f"cq-{sequence}",
                    "source_selections": [
                        {
                            "source": {
                                "kind": "intent",
                                "item_id": "model-old:initial",
                            },
                            "source_question_ids": [],
                        }
                    ],
                    "action": "author",
                    "results": [
                        {"id": "q1", "question": "Who?", "rationale": "Research"}
                    ],
                    "reason": "Clarify question",
                },
                "sources": [
                    {
                        "kind": "intent",
                        "item_id": "model-old:initial",
                        "intent_sequence": 1,
                        "intent_text": "Research",
                        "collection": {"questions": [], "unresolved": []},
                        "source_sha256": "a" * 64,
                    }
                ],
                "result": {"questions": [], "unresolved": []},
                "result_sha256": "b" * 64,
                "links": [],
                "actor_id": "alice",
            },
            datetime.now(UTC),
        )
        for sequence, kind in (
            (2, "cq_decision"),
            (3, "user_message"),
            (4, "cq_decision"),
        )
    ]
    await database.thread_items.insert_many(records)
    path = "/api/threads/model-old/items"
    filtered = await client.get(path, params={"type": "cq_decision", "limit": 1})
    assert filtered.status_code == 200
    assert [item["sequence"] for item in filtered.json()] == [2]
    next_items = await client.get(
        path,
        params={
            "type": "cq_decision",
            "after_sequence": 2,
            "limit": 1,
        },
    )
    assert [item["sequence"] for item in next_items.json()] == [4]
    assert [
        item["sequence"]
        for item in (
            await client.get(
                path,
                params={
                    "limit": 2,
                },
            )
        ).json()
    ] == [1, 2]
    assert (await client.get(path, params={"type": "draft"})).status_code == 422
    assert (
        await client.get(
            path,
            params={"type": "cq_decision"},
            headers={
                "x-test-owner": "bob",
            },
        )
    ).status_code == 404


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_all_messages_beyond_first_page_with_literal_scope_and_cursor(
    http_workflow,
):
    client, service, database, _ = http_workflow
    scope = ThreadScope(project_id="rg", owner_id="alice")
    source = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="source-1",
        revision="source-v1",
        text="source text",
    )
    await service.repository.create(
        ThreadCreate(
            **scope.model_dump(),
            thread_id="old",
            task="annotation",
            branch="main",
            documents=(source,),
            initial_message="Original request is fully searchable",
            initial_status="needs_input",
        )
    )
    old = await service.repository.get("old", scope)
    await service.repository.add_message(
        "old",
        scope,
        "Later Hermeneutic.example with full context",
        old.revision,
    )
    for number in range(55):
        await service.repository.create(
            ThreadCreate(
                **scope.model_dump(),
                thread_id=f"new-{number:02d}",
                task="annotation",
                branch="main",
                documents=(source,),
                initial_message="ordinary item",
                initial_status="needs_input",
            )
        )
    assert "old" not in [
        row["_id"]
        for row in (await client.get("/api/threads", params={"branch": "main"})).json()
    ]
    found = await client.get(
        "/api/threads",
        params={
            "branch": "main",
            "document_id": "source-1",
            "status": "needs_input",
            "q": "HERMENEUTIC.example",
        },
    )
    assert found.status_code == 200, found.text
    assert [row["_id"] for row in found.json()] == ["old"]
    assert (
        found.json()[0]["message_preview"]
        == "Later Hermeneutic.example with full context"
    )
    assert (
        await client.get("/api/threads", params={"q": "HermeneuticXexample"})
    ).json() == []
    assert [
        row["_id"]
        for row in (
            await client.get("/api/threads", params={"q": "fullYsearchable"})
        ).json()
    ] == []
    assert [
        row["_id"]
        for row in (
            await client.get("/api/threads", params={"q": "fully searchable"})
        ).json()
    ] == ["old"]
    assert (
        await client.get(
            "/api/threads",
            params={"q": "Hermeneutic.example"},
            headers={"x-test-owner": "bob"},
        )
    ).json() == []
    assert (
        await client.get(
            "/api/threads",
            params={"q": "Hermeneutic.example", "branch": "review"},
        )
    ).json() == []
    assert (
        await client.get(
            "/api/threads",
            params={"q": "Hermeneutic.example", "document_id": "other"},
        )
    ).json() == []
    assert (
        await client.get(
            "/api/threads",
            params={"q": "Hermeneutic.example", "after": "new-54"},
        )
    ).status_code == 404
    assert (
        await client.get(
            "/api/threads",
            params={"q": "x" * 121},
        )
    ).status_code == 422
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "old", "type": "user_message"}
        )
        == 2
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_cursor_and_pending_message_preview(http_workflow):
    client, service, database, _ = http_workflow
    for thread_id in ("match-a", "match-b", "match-c"):
        response = await client.post(
            "/api/threads/intents",
            json={
                "thread_id": thread_id,
                "document_ids": [],
                "branch": "main",
                "task": "datamodel",
                "intent": "Shared question",
            },
        )
        assert response.status_code == 201, response.text
    first = (
        await client.get("/api/threads", params={"q": "Shared", "limit": 2})
    ).json()
    second = (
        await client.get(
            "/api/threads",
            params={
                "q": "Shared",
                "after": first[-1]["_id"],
                "limit": 2,
            },
        )
    ).json()
    assert len(first) == 2 and len(second) == 1
    assert len({row["_id"] for row in first + second}) == 3
    assert all(row["message_preview"] == "Shared question" for row in first + second)
    assert (
        await client.get(
            "/api/threads",
            params={
                "q": "missing",
                "after": first[-1]["_id"],
            },
        )
    ).status_code == 404

    # A crashed item copy leaves an atomic reservation in the thread document.
    # Discovery must not omit that newest persisted user text.
    scope = ThreadScope(project_id="rg", owner_id="alice")
    thread = await service.repository.get("match-a", scope)
    original_recover = service.repository.recover_item

    async def interrupted(*_args, **_kwargs):
        raise RuntimeError("simulated copy interruption")

    service.repository.recover_item = interrupted
    try:
        with pytest.raises(RuntimeError):
            await service.repository.add_message(
                "match-a",
                scope,
                "Pending literal [*] message",
                thread.revision,
            )
    finally:
        service.repository.recover_item = original_recover
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "match-a",
                "body.text": "Pending literal [*] message",
            }
        )
        == 0
    )
    found = (await client.get("/api/threads", params={"q": "[*]"})).json()
    assert [row["_id"] for row in found] == ["match-a"]
    assert found[0]["message_preview"] == "Pending literal [*] message"
    assert "pending_item" not in found[0]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_source_refresh_is_explicit_scoped_and_keeps_previous_audit(
    http_workflow,
):
    client, service, database, _ = http_workflow
    created = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "refresh-source",
            "document_ids": ["source-1", "source-2"],
            "branch": "main",
            "intent": "Compare sources",
            "task": "datamodel",
        },
    )
    before = created.json()
    assert created.status_code == 201
    service.source_versions["source-1"] = "source-v2"
    path = "/api/threads/refresh-source/documents"
    unchanged = await client.put(
        path,
        json={
            "expected_revision": before["revision"],
            "document_ids": ["source-1", "source-2"],
        },
    )
    assert unchanged.status_code == 200
    assert unchanged.json()["documents"] == before["documents"]
    command = {
        "expected_revision": unchanged.json()["revision"],
        "document_ids": ["source-1", "source-2"],
        "refresh_document_ids": ["source-1"],
    }
    assert (
        await client.put(path, json=command, headers={"x-test-owner": "bob"})
    ).status_code == 404
    assert (
        await client.put(
            path,
            json={
                **command,
                "refresh_document_ids": ["unlinked"],
            },
        )
    ).status_code == 422
    refreshed = await client.put(path, json=command)
    assert refreshed.status_code == 200
    after = refreshed.json()
    assert after["documents"][0]["revision"] == "source-v2"
    assert after["documents"][1] == before["documents"][1]
    assert (await client.put(path, json=command)).status_code == 409
    earlier = await database.thread_items.find_one(
        {
            "thread_id": "refresh-source",
            "type": "documents",
        },
        sort=[("sequence", 1)],
    )
    assert earlier["body"]["documents"] == before["documents"]
    assert (await client.get("/api/threads/refresh-source")).json()[
        "documents"
    ] == after["documents"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_save_intent_discover_and_promote_same_thread(http_workflow):
    client, service, database, prepared_count = http_workflow
    intent = {
        key: value
        for key, value in start_payload("saved").items()
        if key != "selection"
    }
    intent["document_ids"] = [intent.pop("document_id"), "source-2"]
    capabilities = await client.get("/api/threads/capabilities")
    assert capabilities.status_code == 200
    assert capabilities.json()["annotation_ready"] is False
    saved = await client.post("/api/threads/intents", json=intent)
    assert saved.status_code == 201, saved.text
    assert saved.json()["status"] == "needs_input"
    assert saved.json()["intent_preview"] == intent["intent"]
    assert "work" not in saved.json()
    assert prepared_count == []
    assert (await client.post("/api/threads/intents", json=intent)).status_code == 201
    assert await database.threads.count_documents({}) == 1
    assert await database.thread_items.count_documents({}) == 1
    listing = await client.get(
        "/api/threads",
        params={
            "document_id": "source-1",
            "branch": "main",
            "status": "needs_input",
        },
    )
    assert [row["_id"] for row in listing.json()] == ["saved"]
    assert (
        await client.get(
            "/api/threads",
            params={
                "document_id": "source-10",
            },
        )
    ).json() == []
    assert (
        await client.get(
            "/api/threads",
            params={
                "document_id": "source-1",
                "branch": "review",
            },
        )
    ).json() == []
    assert (
        await client.get(
            "/api/threads",
            params={
                "document_id": "source-1",
            },
            headers={"x-test-owner": "bob"},
        )
    ).json() == []
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                **intent,
                "document_ids": ["missing"],
                "thread_id": "missing",
            },
        )
    ).status_code == 404
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                **intent,
                "branch": "private",
                "thread_id": "private",
            },
        )
    ).status_code == 403
    assert (
        await client.post(
            "/api/threads/saved/retry",
            json={
                "expected_revision": 1,
            },
        )
    ).status_code == 409
    note = await client.post(
        "/api/threads/saved/messages",
        json={
            "expected_revision": 1,
            "message_id": "saved-note",
            "text": "Also check Roma",
        },
    )
    assert note.status_code == 200, note.text
    started = await client.post(
        "/api/threads/saved/run",
        json={
            "expected_revision": 2,
            "target_document_id": "source-1",
            "selection": {"provider": "test", "model": "test"},
        },
    )
    assert started.status_code == 202, started.text
    assert started.json()["_id"] == "saved"
    assert started.json()["status"] == "queued"
    assert await database.threads.count_documents({}) == 1
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "saved", "type": "user_message"}
        )
        == 2
    )
    attempt = await database.thread_items.find_one(
        {"thread_id": "saved", "type": "attempt"}
    )
    assert attempt["body"]["intent_item_ids"] == ["saved:initial", "saved-note"]
    assert (
        "Also check Roma"
        in (
            await service.repository.prepared_for(
                await service.repository.get(
                    "saved", ThreadScope(project_id="rg", owner_id="alice")
                )
            )
        )
        .messages[1]
        .content
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_intent_binds_exact_owner_modelling_draft(
    http_workflow, monkeypatch
):
    from datamodel_workflow.routes import threads as thread_routes

    client, _, database, _ = http_workflow
    calls = []

    async def exact_draft(_service, scope, draft, branch, *, check_frozen_sources=None):
        calls.append((scope.owner_id, draft.draft_revision, branch))
        if scope.owner_id != "alice" or draft.draft_revision != 1:
            raise ResourceNotFound("selected modelling draft not found")

    monkeypatch.setattr(thread_routes, "load_saved_modelling_draft", exact_draft)
    reference = {
        "model_thread_id": "model-1",
        "draft_item_id": "draft-1",
        "draft_revision": 1,
    }
    intent = {
        "thread_id": "draft-extract",
        "document_ids": ["source-1"],
        "branch": "main",
        "intent": "Extract petitioners",
        "task": "extraction",
        "model_draft": reference,
    }
    created = await client.post("/api/threads/intents", json=intent)
    assert created.status_code == 201, created.text
    assert created.json()["model_draft"] == reference
    assert (await database.threads.find_one({"_id": "draft-extract"}))[
        "model_draft"
    ] == reference
    monkeypatch.setattr(
        thread_routes,
        "load_saved_modelling_draft",
        lambda *_args, **_kwargs: pytest.fail(
            "replay must not recheck mutable draft state"
        ),
    )
    assert (await client.post("/api/threads/intents", json=intent)).status_code == 201
    assert calls == [("alice", 1, "main")]
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                **intent,
                "model_draft": {**reference, "draft_revision": 2},
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                **intent,
                "thread_id": "wrong-task",
                "task": "annotation",
            },
        )
    ).status_code == 422
    monkeypatch.setattr(thread_routes, "load_saved_modelling_draft", exact_draft)
    assert (
        await client.post(
            "/api/threads/intents", json=intent, headers={"x-test-owner": "bob"}
        )
    ).status_code == 404


@pytest.mark.integration
@pytest.mark.asyncio
async def test_many_linked_documents_and_revision_guard(http_workflow):
    client, service, database, _ = http_workflow
    first = {
        "thread_id": "a",
        "document_ids": ["source-1", "source-2"],
        "branch": "main",
        "intent": "Compare both records",
    }
    second = {**first, "thread_id": "b", "document_ids": ["source-2"]}
    assert (await client.post("/api/threads/intents", json=first)).status_code == 201
    assert (await client.post("/api/threads/intents", json=second)).status_code == 201
    linked = (
        await client.get("/api/threads", params={"document_id": "source-2"})
    ).json()
    assert [row["_id"] for row in linked] == ["b", "a"]
    assert [
        row["_id"]
        for row in (
            await client.get(
                "/api/threads",
                params={"document_id": "source-1"},
            )
        ).json()
    ] == ["a"]
    assert (
        await client.get(
            "/api/threads",
            params={
                "document_id": "source-20",
            },
        )
    ).json() == []
    stored = await service.repository.get(
        "a", ThreadScope(project_id="rg", owner_id="alice")
    )
    source_one = stored.documents[0]
    changed = await client.put(
        "/api/threads/a/documents",
        json={
            "expected_revision": 1,
            "document_ids": ["source-1", "source-3"],
        },
    )
    assert changed.status_code == 200, changed.text
    assert type(source_one).model_validate(changed.json()["documents"][0]) == source_one
    assert changed.json()["revision"] == 2
    service.source_versions["source-1"] = "source-v2"
    replay = await client.post("/api/threads/intents", json=first)
    assert replay.status_code == 201, replay.text
    assert replay.json()["revision"] == 2
    assert type(source_one).model_validate(replay.json()["documents"][0]) == source_one
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                **first,
                "document_ids": ["source-1", "source-3"],
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                **first,
                "intent": "A different initial request",
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/intents", json=first, headers={"x-test-owner": "bob"}
        )
    ).status_code == 404
    assert (
        await client.put(
            "/api/threads/a/documents",
            json={
                "expected_revision": 2,
                "document_ids": ["source-3"],
            },
            headers={"x-test-owner": "bob"},
        )
    ).status_code == 404
    assert (
        await client.put(
            "/api/threads/a/documents",
            json={
                "expected_revision": 1,
                "document_ids": ["source-3"],
            },
        )
    ).status_code == 409
    assert (
        await client.put(
            "/api/threads/a/documents",
            json={
                "expected_revision": 2,
                "document_ids": ["source-3", "source-3"],
            },
        )
    ).status_code == 422
    assert (
        await client.put(
            "/api/threads/a/documents",
            json={
                "expected_revision": 2,
                "document_ids": ["missing"],
            },
        )
    ).status_code == 404
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "a",
                "type": "documents",
            }
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_review_draft_keeps_target_while_other_links_change(http_workflow):
    client, service, database, _ = http_workflow
    saved = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "review-links",
            "document_ids": ["source-1", "source-2"],
            "branch": "main",
            "intent": "Find people in the first record",
        },
    )
    assert saved.status_code == 201
    started = await client.post(
        "/api/threads/review-links/run",
        json={
            "expected_revision": saved.json()["revision"],
            "target_document_id": "source-1",
            "selection": {"provider": "test", "model": "test"},
        },
    )
    assert started.status_code == 202, started.text
    await run_worker(service)
    review = (await client.get("/api/threads/review-links")).json()
    assert review["status"] == "needs_review"
    assert (
        await client.put(
            "/api/threads/review-links/documents",
            json={
                "expected_revision": review["revision"],
                "document_ids": ["source-2"],
            },
        )
    ).status_code == 409
    linked = await client.put(
        "/api/threads/review-links/documents",
        json={
            "expected_revision": review["revision"],
            "document_ids": ["source-1", "source-3"],
        },
    )
    assert linked.status_code == 200, linked.text
    assert linked.json()["current_draft"] == review["current_draft"]
    attempt = await database.thread_items.find_one(
        {
            "thread_id": "review-links",
            "type": "attempt",
        }
    )
    assert [doc["document_id"] for doc in attempt["body"]["documents"]] == ["source-1"]
    assert (
        await client.get(
            "/api/threads",
            params={
                "document_id": "source-3",
            },
        )
    ).json()[0]["_id"] == "review-links"
    note = await client.post(
        "/api/threads/review-links/messages",
        json={
            "expected_revision": linked.json()["revision"],
            "message_id": "post-draft-note",
            "text": "Discuss another label",
        },
    )
    assert note.status_code == 200, note.text
    retry = await client.post(
        "/api/threads/review-links/retry",
        json={
            "expected_revision": note.json()["revision"],
        },
    )
    assert retry.status_code == 202, retry.text
    assert retry.json()["status"] == "queued"
    attempts = (
        await database.thread_items.find(
            {
                "thread_id": "review-links",
                "type": "attempt",
            }
        )
        .sort("sequence", 1)
        .to_list(2)
    )
    assert attempts[0]["body"]["intent_item_ids"] == ["review-links:initial"]
    assert attempts[1]["body"]["intent_item_ids"] == ["review-links:initial"]
    assert (
        await client.post(
            "/api/threads/review-links/messages",
            json={
                "expected_revision": retry.json()["revision"],
                "message_id": "during-queue",
                "text": "Do not append during a run",
            },
        )
    ).status_code == 409


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_discussion_and_idempotent_notes(http_workflow):
    client, _, database, prepared_count = http_workflow
    created = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "model-talk",
            "task": "datamodel",
            "document_ids": [],
            "branch": "main",
            "intent": "Discuss the model scope",
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["documents"] == []
    assert (
        await client.post(
            "/api/threads/model-talk/run",
            json={
                "expected_revision": 1,
                "target_document_id": "source-1",
                "selection": {"provider": "test", "model": "test"},
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                "thread_id": "invalid",
                "task": "annotation",
                "document_ids": [],
                "intent": "Need a source",
            },
        )
    ).status_code == 422
    note = {
        "expected_revision": 1,
        "message_id": "note-1",
        "text": "Consider a shared place class",
    }
    saved = await client.post("/api/threads/model-talk/messages", json=note)
    assert saved.status_code == 200, saved.text
    assert saved.json()["revision"] == 2
    repeated = await client.post("/api/threads/model-talk/messages", json=note)
    assert repeated.status_code == 200
    assert repeated.json()["revision"] == 2
    assert (
        await client.post(
            "/api/threads/model-talk/messages",
            json={
                **note,
                "text": "Different text",
            },
        )
    ).status_code == 409
    linked = await client.put(
        "/api/threads/model-talk/documents",
        json={
            "expected_revision": 2,
            "document_ids": ["source-1", "source-2"],
        },
    )
    assert linked.status_code == 200, linked.text
    assert len(linked.json()["documents"]) == 2
    assert (
        await client.put(
            "/api/threads/model-talk/documents",
            json={
                "expected_revision": 3,
                "document_ids": [],
            },
        )
    ).status_code == 200
    assert prepared_count == []
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "model-talk",
                "type": "user_message",
            }
        )
        == 2
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_long_saved_discussion_rejects_run_before_preparation(http_workflow):
    client, _, database, prepared_count = http_workflow
    saved = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "long-intent",
            "document_ids": ["source-1"],
            "intent": "A" * 15990,
        },
    )
    assert saved.status_code == 201
    note = await client.post(
        "/api/threads/long-intent/messages",
        json={
            "expected_revision": 1,
            "message_id": "more",
            "text": "B" * 20,
        },
    )
    assert note.status_code == 200
    denied = await client.post(
        "/api/threads/long-intent/run",
        json={
            "expected_revision": 2,
            "target_document_id": "source-1",
            "selection": {"provider": "test", "model": "test"},
        },
    )
    assert denied.status_code == 409, denied.text
    assert denied.json()["detail"]["code"] == "state_conflict"
    assert prepared_count == []
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "long-intent",
                "type": "attempt",
            }
        )
        == 0
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_list_newest_activity_cursor_ties_and_scope(http_workflow):
    client, service, database, _ = http_workflow
    await service.repository.ensure_indexes()
    for thread_id, documents, branch, owner in (
        ("a", ["source-1"], "main", "alice"),
        ("b", ["source-1"], "main", "alice"),
        ("c", ["source-1"], "main", "alice"),
        ("other-doc", ["source-2"], "main", "alice"),
        ("other-branch", ["source-1"], "review", "alice"),
        ("other-owner", ["source-1"], "main", "bob"),
    ):
        created = await client.post(
            "/api/threads/intents",
            json={
                "thread_id": thread_id,
                "document_ids": documents,
                "branch": branch,
                "intent": f"Discuss {thread_id}",
            },
            headers={"x-test-owner": owner},
        )
        assert created.status_code == 201, created.text
    same = datetime(2026, 9, 23, 12, tzinfo=UTC)
    await database.threads.update_many({}, {"$set": {"updated_at": same}})
    await database.threads.update_one(
        {"_id": "b"},
        {
            "$set": {
                "updated_at": same + timedelta(minutes=1),
            }
        },
    )
    filters = {"branch": "main", "document_id": "source-1", "limit": 2}
    first = await client.get("/api/threads", params=filters)
    assert first.status_code == 200, first.text
    assert [row["_id"] for row in first.json()] == ["b", "c"]
    second = await client.get(
        "/api/threads",
        params={
            **filters,
            "after": first.json()[-1]["_id"],
        },
    )
    assert [row["_id"] for row in second.json()] == ["a"]
    assert (
        await client.get(
            "/api/threads",
            params={
                **filters,
                "after": "a",
            },
        )
    ).json() == []
    for forbidden_cursor in ("other-doc", "other-branch", "other-owner"):
        response = await client.get(
            "/api/threads",
            params={
                **filters,
                "after": forbidden_cursor,
            },
        )
        assert response.status_code == 404, response.text


@pytest.mark.integration
@pytest.mark.asyncio
async def test_history_dates_corpus_and_exact_recorded_recipe_pin(http_workflow):
    client, service, database, _ = http_workflow
    await service.repository.ensure_indexes()
    for identifier, owner in (
        ("history-a", "alice"),
        ("history-b", "alice"),
        ("newer", "alice"),
        ("foreign", "bob"),
    ):
        response = await client.post(
            "/api/threads",
            json=start_payload(identifier),
            headers={"x-test-owner": owner},
        )
        assert response.status_code == 202, response.text
    original = await database.thread_items.find_one(
        {"thread_id": "history-a", "type": "attempt"}
    )
    pin = original["body"]["prepared"]["prompt_source"]
    timestamp = datetime(2026, 9, 20, 12, tzinfo=UTC)
    await database.threads.update_many(
        {}, {"$set": {"created_at": timestamp, "updated_at": timestamp}}
    )
    await database.threads.update_one(
        {"_id": "newer"},
        {
            "$set": {
                "created_at": timestamp + timedelta(days=1),
            }
        },
    )
    # The historical selector must use the immutable audit item, even when work
    # now holds a later recipe selection. Listing never revalidates live recipes.
    await database.threads.update_one(
        {"_id": "history-a"},
        {
            "$set": {
                "work.last_error": "connection_unavailable",
            }
        },
    )
    filters = {
        "corpus_id": "rg",
        "created_after": timestamp.isoformat(),
        "created_before": "2026-09-20T14:00:00+02:00",
        "limit": 1,
        "recipe_repository": pin["repository"],
        "recipe_commit_sha": pin["commit_sha"],
        "recipe_path": pin["path"],
    }
    first = await client.get("/api/threads", params=filters)
    assert first.status_code == 200, first.text
    assert [row["_id"] for row in first.json()] == ["history-b"]
    second = await client.get("/api/threads", params={**filters, "after": "history-b"})
    assert [row["_id"] for row in second.json()] == ["history-a"]
    assert (
        await client.get("/api/threads", params={**filters, "corpus_id": "other"})
    ).json() == []
    assert (
        await client.get(
            "/api/threads", params={**filters, "recipe_commit_sha": "e" * 40}
        )
    ).json() == []
    for cursor in ("newer", "foreign"):
        assert (
            await client.get("/api/threads", params={**filters, "after": cursor})
        ).status_code == 404
    rejection = await client.get(
        "/api/threads", params={"recipe_commit_sha": pin["commit_sha"]}
    )
    assert rejection.status_code == 422, rejection.text
    assert (
        rejection.json()["detail"]["code"]
        == "thread.history.recipe_identity_incomplete"
    )
    rejection = await client.get(
        "/api/threads",
        params={
            "created_after": (timestamp + timedelta(days=1)).isoformat(),
            "created_before": timestamp.isoformat(),
        },
    )
    assert rejection.status_code == 422, rejection.text
    assert rejection.json()["detail"]["code"] == "thread.history.bounds_reversed"


async def run_worker(service):
    worker = ThreadWorker(
        service.queue,
        WorkflowExecutor(1),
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
        document=(
            await service.repository.prepared_for(
                await service.repository.get(
                    "t1", ThreadScope(project_id="rg", owner_id="alice")
                )
            )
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
    assert await service.repository.prepared_for(
        copy_stored
    ) == await service.repository.prepared_for(origin_stored)
    assert copy_stored.current_draft.revision == original["current_draft"]["revision"]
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
    assert (await service.repository.decode_item(stored)).body.content.model_dump(
        mode="json"
    )["report"]["valid"] is False
    assert (await service.repository.decode_item(stored)).body.content.model_dump(
        mode="json"
    )["copied_from"] == "invalid"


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
        request=ExampleSelectionRequest(
            query=query,
            query_text=query_text,
            branch="main",
            task="annotation",
            snapshot_sha256=SNAPSHOT.closure_sha256,
        ),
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
            max_output_tokens=WORKFLOW.max_output_tokens,
        ),
        prompt_yaml=bundled_annotation_prompt(),
        source=PROMPT,
    )
    assert 'Header: "😀 Abardus"' in prepared.messages[1].content
    assert "--- ANNOTATION EXAMPLE 1 ---" in prepared.messages[1].content
    assert prepared.example_documents == (accepted_doc,)
