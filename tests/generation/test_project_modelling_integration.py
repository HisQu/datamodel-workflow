"""A versioned non-RG source reaches the existing modelling queue and review."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi import FastAPI, Header
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.runtime import modelling as modelling_runtime

from src.datamodel_workflow.runtime import inputs as workflow_inputs
from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.corpus.config import CorpusPolicy
from src.datamodel_workflow.generation.modelling import (
    PreparedModellingRun,
    run_modelling,
)
from src.datamodel_workflow.generation.modelling_output import encode_modelling_result
from src.datamodel_workflow.projects.config import ProjectConfig
from src.datamodel_workflow.projects.corpus_sources import installed_corpus_source
from src.datamodel_workflow.routes.threads import create_thread_router
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.models import ThreadScope
from src.datamodel_workflow.threads.config import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService
from src.datamodel_workflow.threads.worker import ThreadWorker
from tests.support.modelling_runtime import COMMIT, IRI
from tests.support.modelling_runtime import modelling_runtime_fixture as _fixture

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_non_rg_revision_flows_through_modelling_review_and_explicit_refresh(
    disposable_mongo, monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings, _ = _fixture(monkeypatch)
    settings = settings.model_copy(update={"project": ProjectConfig(
        project_id="reports", corpus_id="annual", corpus_adapter="versioned",
        corpus_policy=CorpusPolicy(read_user_ids=("reader",), edit_user_ids=("reader",)),
    )})
    monkeypatch.setattr(modelling_runtime, "load_thread_documents", workflow_inputs.load_thread_documents)
    from MongoDBAPI import database_connector

    async def database(_name: str):
        return disposable_mongo

    monkeypatch.setattr(database_connector, "get_db", database)
    source = installed_corpus_source(settings.project, disposable_mongo)
    await source.repository.ensure_indexes()
    scope = source.scope
    first = await source.repository.save(
        scope, "annual/2024:alpha", sections=("Alice petitioned.",),
        expected_revision=None, operation_id="create-alpha", author_id="reader", reason="source entry",
    )
    await source.repository.save(
        scope, "annual/2024:beta", sections=("Bob petitioned.",),
        expected_revision=None, operation_id="create-beta", author_id="reader", reason="source entry",
    )
    policy = WorkerPolicy(poll_seconds=0.01)
    service = ThreadService(ThreadRepository(disposable_mongo),
                            AcceptanceService(disposable_mongo), policy=policy)
    await service.acceptance.ensure_indexes()

    async def factory():
        return service

    async def authorized(x_owner: str = Header(default="reader")) -> dict[str, str]:
        return {"_id": x_owner}

    async def check_branch(_branch: str) -> None:
        return None

    async def load_documents(document_ids: list[str], owner: ThreadScope):
        return await workflow_inputs.load_thread_references(document_ids, owner, settings)

    async def prepare_model(**kwargs):
        return await modelling_runtime.prepare_modelling_request(settings=settings, **kwargs)

    async def prepare_annotation(_body, _scope):
        raise AssertionError("annotation was not selected")

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(create_thread_router(
        project_id="reports", corpus_id="annual", service_factory=factory,
        prepare=prepare_annotation, check_branch=check_branch,
        load_documents=load_documents, prepare_model=prepare_model,
        corpus_policy=settings.project.corpus_policy,
    ))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        created = await client.post("/api/threads/intents", json={
            "thread_id": "reports-model", "task": "datamodel", "branch": "proposal",
            "document_ids": ["annual/2024:alpha", "annual/2024:beta"],
            "intent": "Identify people in these reports.",
        })
        assert created.status_code == 201, created.text
        assert {doc["project_id"] for doc in created.json()["documents"]} == {"reports"}
        queued = await client.post("/api/threads/reports-model/model", json={
            "expected_revision": created.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["annual/2024:alpha", "annual/2024:beta"],
            "intent_item_id": "reports-model:initial",
        })
        assert queued.status_code == 202, queued.text
        stored = await disposable_mongo.threads.find_one({"_id": "reports-model"})
        frozen = PreparedModellingRun.model_validate_json(json.dumps(stored["work"]["prepared"]))
        assert frozen.inputs.sources[0].document == first.document
        assert frozen.inputs.project_id == "reports"
        assert frozen.prompt_source.commit_sha == COMMIT

        corrected = await source.repository.save(
            scope, "annual/2024:alpha", sections=("Alicia petitioned.",),
            expected_revision=first.document.revision, operation_id="fix-alpha",
            author_id="reader", reason="transcription correction",
        )
        assert frozen.inputs.sources[0].text == "Alice petitioned."
        assert corrected.document != first.document

        model = {
            "summary": "Alice is named in the first report.",
            "tbox": (f"@prefix m: <{IRI}> . "
                     "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
                     "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
                     "m: a owl:Ontology . m:Person a owl:Class ; rdfs:label \"Person\" ."),
            "abox": f"@prefix m: <{IRI}> . m:alice a m:Person .",
            "shapes": (f"@prefix m: <{IRI}> . "
                       "@prefix sh: <http://www.w3.org/ns/shacl#> . "
                       "m:PersonShape a sh:NodeShape ; sh:targetClass m:Person ."),
            "queries": [{"question_id": "q1", "query": f"ASK {{ ?person a <{IRI}Person> }}"}],
            "evidence": [{
                "subject_iri": IRI + "alice", "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                "object": {"kind": "uri", "value": IRI + "Person"},
                "source_id": frozen.inputs.sources[0].source_id,
                "segment_id": "header", "start": 0, "end": 5,
                "quote": "Alice", "basis": "explicit",
            }],
        }
        plan = {"summary": "The reports name people.", "questions": [{
            "id": "q1", "question": "Is a person named?",
            "rationale": "The request asks for people.",
        }]}

        async def execute(payload, _owner_id):
            prepared = PreparedModellingRun.model_validate_json(json.dumps(payload))
            replies = [CompletionResponse(message=Message(role="assistant", content=json.dumps(item)))
                       for item in (plan, *([model] * 5))]
            async with CompletionService(MockAdapter(replies)) as completion:
                result = await run_modelling(prepared, service=completion)
            output = encode_modelling_result(prepared, result)
            return output.model_dump(mode="json"), output.report.valid

        worker = ThreadWorker(service.queue, execute, policy=policy)
        await worker.recover()
        await worker.run(stop=asyncio.Event(), until_idle=True)
        current = (await client.get("/api/threads/reports-model")).json()
        assert current["status"] == "needs_review", current
        draft = current["current_draft"]
        reviewed = await client.post("/api/threads/reports-model/review", json={
            "expected_revision": current["revision"], "draft_item_id": draft["item_id"],
            "draft_revision": draft["revision"], "decision": "reviewed",
        })
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["status"] == "accepted"

        continued = await client.post("/api/threads/reports-model/continue", json={
            "expected_revision": reviewed.json()["revision"],
        })
        assert continued.status_code == 200, continued.text
        refreshed = await client.put("/api/threads/reports-model/documents", json={
            "expected_revision": continued.json()["revision"],
            "document_ids": ["annual/2024:alpha", "annual/2024:beta"],
            "refresh_document_ids": ["annual/2024:alpha"],
        })
        assert refreshed.status_code == 200, refreshed.text
        assert refreshed.json()["documents"][0]["revision"] == corrected.document.revision
        note = await client.post("/api/threads/reports-model/messages", json={
            "expected_revision": refreshed.json()["revision"],
            "message_id": "corrected-source", "text": "Reconsider the corrected name.",
        })
        assert note.status_code == 200, note.text
        next_attempt = await client.post("/api/threads/reports-model/model", json={
            "expected_revision": note.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["annual/2024:alpha", "annual/2024:beta"],
            "intent_item_id": "corrected-source",
            "prior_draft_item_id": draft["item_id"],
        })
        assert next_attempt.status_code == 202, next_attempt.text
        next_stored = await disposable_mongo.threads.find_one({"_id": "reports-model"})
        next_frozen = PreparedModellingRun.model_validate_json(
            json.dumps(next_stored["work"]["prepared"]))
        assert next_frozen.inputs.sources[0].document == corrected.document
        assert next_frozen.inputs.sources[0].text == "Alicia petitioned."
        items = (await client.get("/api/threads/reports-model/items")).json()
        old_attempt = next(item for item in items if item["type"] == "attempt")
        assert old_attempt["body"]["documents"][0]["revision"] == first.document.revision

        # The old mock proposal quotes Alice. It fails against Alicia and cannot
        # be approved or refreshed merely because validation put it in needs_input.
        await worker.run(stop=asyncio.Event(), until_idle=True)
        invalid = (await client.get("/api/threads/reports-model")).json()
        assert invalid["status"] == "needs_input" and invalid["current_draft"]
        third = await source.repository.save(
            scope, "annual/2024:alpha", sections=("Alicia Marie petitioned.",),
            expected_revision=corrected.document.revision, operation_id="fix-again",
            author_id="reader", reason="second correction",
        )
        refresh_body = {
            "expected_revision": invalid["revision"],
            "document_ids": ["annual/2024:alpha", "annual/2024:beta"],
            "refresh_document_ids": ["annual/2024:alpha"],
        }
        blocked = await client.put("/api/threads/reports-model/documents", json=refresh_body)
        assert blocked.status_code == 409
        assert (await client.post("/api/threads/reports-model/review", json={
            "expected_revision": invalid["revision"],
            "draft_item_id": invalid["current_draft"]["item_id"],
            "draft_revision": invalid["current_draft"]["revision"],
            "decision": "reviewed",
        })).status_code == 409
        changes = await client.post("/api/threads/reports-model/review", json={
            "expected_revision": invalid["revision"],
            "draft_item_id": invalid["current_draft"]["item_id"],
            "draft_revision": invalid["current_draft"]["revision"],
            "decision": "changes_requested",
        })
        assert changes.status_code == 200, changes.text
        refreshed_again = await client.put("/api/threads/reports-model/documents", json={
            **refresh_body, "expected_revision": changes.json()["revision"],
        })
        assert refreshed_again.status_code == 200, refreshed_again.text
        assert refreshed_again.json()["documents"][0]["revision"] == third.document.revision
