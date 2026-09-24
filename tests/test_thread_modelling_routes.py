"""Two-source modelling through HTTP, one queue, and the shared proposal engine."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from fastapi import FastAPI, Header, HTTPException
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.generation.context import CompletionSelection
from src.datamodel_workflow.generation.modelling import (
    ModellingInput, PreparedModellingRun, prepare_modelling, run_modelling,
)
from src.datamodel_workflow.generation.modelling_output import encode_modelling_result
from src.datamodel_workflow.generation.prompts import (
    PersonalPromptChoice, bundled_modelling_prompt,
)
from src.datamodel_workflow.routes.threads import StartAnnotation, create_thread_router
from src.datamodel_workflow.threads.acceptance import AcceptanceService
from src.datamodel_workflow.threads.models import ThreadScope
from src.datamodel_workflow.threads.queue import WorkerPolicy
from src.datamodel_workflow.threads.repository import ThreadRepository
from src.datamodel_workflow.threads.service import ThreadService
from src.datamodel_workflow.threads.worker import ThreadWorker

from tests.test_modelling_engine import SOURCE, _inputs, _model, _plan, _source

pytest_plugins = ("tests.wp5_fixtures",)
POLICY = WorkerPolicy(poll_seconds=0.01)
SELECTION = {"provider": "test", "model": "test"}


@pytest_asyncio.fixture
async def model_http(disposable_wp5_db) -> AsyncIterator[tuple[AsyncClient, ThreadService, object, dict[str, object]]]:
    repository = ThreadRepository(disposable_wp5_db)
    acceptance = AcceptanceService(disposable_wp5_db)
    service = ThreadService(repository, acceptance, policy=POLICY)
    await acceptance.ensure_indexes()
    state: dict[str, object] = {
        "sources": {"s1": _source("s1", "Alice petitioned."),
                    "s2": _source("s2", "Bob petitioned.")},
        "fixtures": [], "calls": [], "preparations": [], "choices": [],
        "allowed_branches": {"proposal"},
    }

    async def prepare_annotation(_body: StartAnnotation, _scope: ThreadScope):
        raise AssertionError("annotation preparation must not run for a modelling thread")

    async def check_branch(branch: str) -> None:
        if branch not in state["allowed_branches"]:
            raise HTTPException(403, "branch access denied")

    async def load_documents(document_ids: list[str], scope: ThreadScope):
        if scope.project_id != "rg":
            raise HTTPException(403, "project access denied")
        sources = state["sources"]
        assert isinstance(sources, dict)
        try:
            return tuple(sources[item].document for item in document_ids)
        except KeyError as error:
            raise LookupError("source not found") from error

    async def prepare_model(
        *, document_ids: tuple[str, ...], intent: str, branch: str,
        selection: CompletionSelection, scope: ThreadScope,
        personal_prompt: PersonalPromptChoice | None,
    ) -> PreparedModellingRun:
        preparations = state["preparations"]
        assert isinstance(preparations, list)
        preparations.append((document_ids, intent, branch, scope.owner_id))
        choices = state["choices"]
        assert isinstance(choices, list)
        choices.append(personal_prompt)
        sources = state["sources"]
        assert isinstance(sources, dict)
        inputs: ModellingInput = _inputs(
            intent=intent, branch=branch, selection=selection,
            sources=tuple(sources[item] for item in document_ids),
        )
        source = SOURCE
        prompt_yaml = bundled_modelling_prompt()
        if personal_prompt is not None:
            source = SOURCE.model_copy(update={
                "scope": "personal", "owner_id": personal_prompt.owner_id,
                "path": f"prompts/personal/{personal_prompt.owner_id}/{personal_prompt.set_id}.yaml",
                "commit_sha": personal_prompt.commit_sha,
            })
            prompt_yaml = prompt_yaml.replace(
                "Help a historian develop a model", "Help a researcher develop a model",
            )
        return prepare_modelling(inputs, prompt_yaml=prompt_yaml, source=source)

    async def factory() -> ThreadService:
        return service

    async def authorized(x_test_owner: str = Header(default="alice")) -> dict[str, str]:
        return {"_id": x_test_owner}

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(create_thread_router(
        project_id="rg", service_factory=factory, prepare=prepare_annotation,
        check_branch=check_branch, load_documents=load_documents,
        prepare_model=prepare_model,
    ))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, service, disposable_wp5_db, state


async def _run_worker(service: ThreadService, state: dict[str, object]) -> None:
    async def execute(payload: dict[str, object]) -> tuple[dict[str, object], bool]:
        prepared = PreparedModellingRun.model_validate_json(json.dumps(payload))
        fixtures = state["fixtures"]
        assert isinstance(fixtures, list)
        responses = fixtures.pop(0)
        adapter = MockAdapter(responses)
        async with CompletionService(adapter) as completion:
            result = await run_modelling(prepared, service=completion)
        calls = state["calls"]
        assert isinstance(calls, list)
        calls.append(adapter.requests)
        durable = encode_modelling_result(prepared, result)
        return durable.model_dump(mode="json"), durable.report.valid

    worker = ThreadWorker(service.queue, execute, policy=POLICY)
    await worker.recover()
    import asyncio

    await worker.run(stop=asyncio.Event(), until_idle=True)


def _response(content: str) -> CompletionResponse:
    return CompletionResponse(message=Message(role="assistant", content=content))


def _model_run_body(revision: int, *, message_id: str, prior: str | None = None) -> dict[str, object]:
    return {
        "expected_revision": revision, "selection": SELECTION,
        "document_ids": ["s1", "s2"], "intent_item_id": message_id,
        "prior_draft_item_id": prior,
    }


async def _start(client: AsyncClient, thread_id: str) -> dict[str, object]:
    response = await client.post("/api/threads/intents", json={
        "thread_id": thread_id, "task": "datamodel", "branch": "proposal",
        "document_ids": ["s1", "s2"], "intent": "Model petitioners in both documents.",
    })
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_model_route_freezes_selected_personal_recipe(model_http) -> None:
    client, _, database, state = model_http
    thread = await _start(client, "personal-recipe")
    choice = {"owner_id": "colleague", "set_id": "rg_modelling_v1", "commit_sha": "e" * 40}
    response = await client.post(
        "/api/threads/personal-recipe/model",
        json={**_model_run_body(thread["revision"], message_id="personal-recipe:initial"),
              "personal_prompt": choice},
    )
    assert response.status_code == 202, response.text
    assert state["choices"] == [PersonalPromptChoice.model_validate(choice)]
    stored = await database.threads.find_one({"_id": "personal-recipe"})
    prepared = stored["work"]["prepared"]
    assert prepared["prompt_source"]["scope"] == "personal"
    assert prepared["prompt_source"]["path"] == "prompts/personal/colleague/rg_modelling_v1.yaml"
    assert prepared["prompt_source"]["commit_sha"] == "e" * 40
    assert "Help a researcher develop a model" in prepared["prompt_yaml"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_two_source_correction_keeps_first_draft_and_review_receipt(model_http) -> None:
    client, service, database, state = model_http
    thread = await _start(client, "historian")
    assert thread["status"] == "needs_input"
    assert state["calls"] == []
    assert (await client.post("/api/threads/historian/model", json={
        **_model_run_body(thread["revision"], message_id="historian:initial"),
        "document_ids": ["s1", "missing"],
    })).status_code == 422
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append([_response(_plan()), _response(_model())])
    queued = await client.post("/api/threads/historian/model", json=
                               _model_run_body(thread["revision"], message_id="historian:initial"))
    assert queued.status_code == 202, queued.text
    assert queued.json()["status"] == "queued"
    await _run_worker(service, state)
    first = (await client.get("/api/threads/historian")).json()
    assert first["status"] == "needs_review"
    first_id = first["current_draft"]["item_id"]
    items = (await client.get("/api/threads/historian/items")).json()
    draft = next(item for item in items if item["item_id"] == first_id)
    content = draft["body"]["content"]
    assert content["kind"] == "datamodel" and content["report"]["valid"]
    assert [source["source_id"] for source in content["stages"][1]["proposal"]["evidence"]] == ["s1"]
    assert content["assistant_messages"][0]["text"] == json.loads(_plan())["summary"]
    assert content["stages"][-1]["candidate"]["tbox_patch"]["additions_nt"]
    search = await client.get("/api/threads", params={"q": "petitioner relation"})
    assert search.status_code == 200 and [row["_id"] for row in search.json()] == ["historian"]
    assert (await client.get("/api/threads", params={
        "q": "petitioner relation",
    }, headers={"x-test-owner": "bob"})).json() == []
    assert (await client.get("/api/threads", params={
        "q": "SHACL requirements are review proposals",
    })).json() == []
    assert await database.accepted_results.count_documents({}) == 0
    assert (await client.post("/api/threads/historian/accept", json={
        "operation_id": "annotation-accept", "draft_item_id": first_id,
        "draft_revision": 1, "expected_accepted_revision": 0,
    })).status_code == 409

    reviewed = await client.post("/api/threads/historian/review", json={
        "expected_revision": first["revision"], "draft_item_id": first_id,
        "draft_revision": 1, "decision": "reviewed",
    })
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "accepted"
    assert await database.accepted_results.count_documents({}) == 0
    continued = await client.post("/api/threads/historian/continue", json={
        "expected_revision": reviewed.json()["revision"],
    })
    assert continued.status_code == 200, continued.text
    assert continued.json()["status"] == "needs_input"
    assert (await client.post("/api/threads/historian/review", json={
        "expected_revision": continued.json()["revision"], "draft_item_id": first_id,
        "draft_revision": 1, "decision": "reviewed",
    })).status_code == 409
    note = await client.post("/api/threads/historian/messages", json={
        "expected_revision": continued.json()["revision"], "message_id": "correction-1",
        "text": "Also ask when the petition happened and specify people.",
    })
    assert note.status_code == 200, note.text
    assert len(state["calls"]) == 1  # saving prose alone never invokes a provider
    changed_plan = json.loads(_plan())
    changed_plan["questions"][0]["question"] = "Which people petitioned?"
    changed_plan["questions"][0]["rationale"] = "The correction specifies people."
    changed_plan["questions"].append({
        "id": "q2", "question": "When was the petition?",
        "rationale": "The correction asks for timing.",
    })
    changed_model = json.loads(_model())
    changed_model["queries"].append({
        "question_id": "q2", "query": "ASK { ?p a <https://example.org/own#Petition> }",
    })
    fixtures.append([_response(json.dumps(changed_plan)), _response(json.dumps(changed_model))])
    second = await client.post("/api/threads/historian/model", json=_model_run_body(
        note.json()["revision"], message_id="correction-1", prior=first_id,
    ))
    assert second.status_code == 202, second.text
    await _run_worker(service, state)
    latest = (await client.get("/api/threads/historian")).json()
    assert latest["status"] == "needs_review"
    assert latest["current_draft"]["item_id"] != first_id
    new_items = (await client.get("/api/threads/historian/items")).json()
    current = next(item for item in new_items if item["item_id"] == latest["current_draft"]["item_id"])
    assert {change["kind"] for change in current["body"]["content"]["cq_changes"]} == {
        "added", "revised",
    }
    assert next(item for item in new_items if item["item_id"] == first_id)["body"]["content"] == content
    receipts = [item for item in new_items if item["type"] == "model_review"]
    assert len(receipts) == 1 and receipts[0]["body"]["draft_item_id"] == first_id
    assert await database.accepted_results.count_documents({}) == 0
    wrong_review = await client.post("/api/threads/historian/review", json={
        "expected_revision": latest["revision"], "draft_item_id": first_id,
        "draft_revision": 1, "decision": "reviewed",
    })
    assert wrong_review.status_code == 409
    correction = await client.post("/api/threads/historian/messages", json={
        "expected_revision": latest["revision"], "message_id": "correction-2",
        "text": "Clarify the second draft.",
    })
    assert correction.status_code == 200
    assert (await client.post("/api/threads/historian/model", json=_model_run_body(
        correction.json()["revision"], message_id="correction-2", prior=first_id,
    ))).status_code == 409


@pytest.mark.integration
@pytest.mark.asyncio
async def test_model_scope_source_guards_and_frozen_retry(model_http) -> None:
    client, service, database, state = model_http
    thread = await _start(client, "guarded")
    body = _model_run_body(thread["revision"], message_id="guarded:initial")
    assert (await client.post("/api/threads/guarded/model", json=body,
                              headers={"x-test-owner": "bob"})).status_code == 404
    assert (await client.post("/api/threads/guarded/model", json={
        **body, "expected_revision": 99,
    })).status_code == 409
    assert (await client.post("/api/threads/guarded/model", json={
        **body, "intent_item_id": "another:initial",
    })).status_code == 422
    assert (await client.post("/api/threads/guarded/model", json={
        **body, "prior_draft_item_id": "another-draft",
    })).status_code == 422
    assert (await client.post("/api/threads/guarded/model", json={
        **body, "document_ids": ["s1", "unlinked"],
    })).status_code == 422
    sources = state["sources"]
    assert isinstance(sources, dict)
    sources["s1"] = _source("s1", "Alice changed the source.")
    assert (await client.post("/api/threads/guarded/model", json=body)).status_code == 409
    sources["s1"] = _source("s1", "Alice petitioned.")
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append([_response("invalid plan")])
    queued = await client.post("/api/threads/guarded/model", json=body)
    assert queued.status_code == 202, queued.text
    saved = await database.threads.find_one({"_id": "guarded"})
    frozen = saved["work"]["prepared"]
    assert (await client.post("/api/threads/guarded/messages", json={
        "expected_revision": queued.json()["revision"], "message_id": "queued-note",
        "text": "A note cannot alter a queued attempt.",
    })).status_code == 409
    await _run_worker(service, state)
    failed_draft = (await client.get("/api/threads/guarded")).json()
    assert failed_draft["status"] == "needs_input"
    review = await client.post("/api/threads/guarded/review", json={
        "expected_revision": failed_draft["revision"],
        "draft_item_id": failed_draft["current_draft"]["item_id"],
        "draft_revision": 1, "decision": "reviewed",
    })
    assert review.status_code == 409
    sources["s1"] = _source("s1", "Further changed source.")
    state["allowed_branches"] = set()
    assert (await client.post("/api/threads/guarded/retry", json={
        "expected_revision": failed_draft["revision"],
    })).status_code == 403
    state["allowed_branches"] = {"proposal"}
    retry = await client.post("/api/threads/guarded/retry", json={
        "expected_revision": failed_draft["revision"],
    })
    assert retry.status_code == 202, retry.text
    repeated = await database.threads.find_one({"_id": "guarded"})
    assert repeated["work"]["prepared"] == frozen
    assert state["preparations"] == [(("s1", "s2"), "Model petitioners in both documents.",
                                     "proposal", "alice"),
                                    (("s1", "s2"), "Model petitioners in both documents.",
                                     "proposal", "alice")]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_failed_attempt_without_draft_can_take_explicit_correction(model_http) -> None:
    client, service, database, state = model_http
    thread = await _start(client, "interrupted")
    assert (await client.post("/api/threads/intents", json={
        "thread_id": "forbidden", "task": "datamodel", "branch": "private",
        "document_ids": ["s1"], "intent": "Question",
    })).status_code == 403
    first = await client.post("/api/threads/interrupted/model", json=_model_run_body(
        thread["revision"], message_id="interrupted:initial",
    ))
    assert first.status_code == 202
    # No fixture makes the injected mock executor fail before producing a draft.
    await _run_worker(service, state)
    failed = (await client.get("/api/threads/interrupted")).json()
    assert failed["status"] == "failed" and failed["current_draft"] is None
    assert (await client.post("/api/threads/interrupted/model", json=_model_run_body(
        failed["revision"], message_id="interrupted:initial",
    ))).status_code == 422
    note = await client.post("/api/threads/interrupted/messages", json={
        "expected_revision": failed["revision"], "message_id": "new-instruction",
        "text": "Use the same evidence and add dates.",
    })
    assert note.status_code == 200
    second = await client.post("/api/threads/interrupted/model", json=_model_run_body(
        note.json()["revision"], message_id="new-instruction",
    ))
    assert second.status_code == 202, second.text
    stored = await database.threads.find_one({"_id": "interrupted"})
    inputs = stored["work"]["prepared"]["inputs"]
    assert inputs["intent"] == "Model petitioners in both documents."
    assert inputs["correction"] == "Use the same evidence and add dates."
    assert inputs["prior_proposal"] is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_invalid_plan_draft_can_take_new_correction_without_replaying_it(model_http) -> None:
    client, service, database, state = model_http
    thread = await _start(client, "invalid-plan")
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append([_response("not a JSON plan")])
    first = await client.post("/api/threads/invalid-plan/model", json=_model_run_body(
        thread["revision"], message_id="invalid-plan:initial",
    ))
    assert first.status_code == 202, first.text
    await _run_worker(service, state)
    failed = (await client.get("/api/threads/invalid-plan")).json()
    assert failed["status"] == "needs_input"
    prior_id = failed["current_draft"]["item_id"]
    prior_item = next(item for item in (await client.get("/api/threads/invalid-plan/items")).json()
                      if item["item_id"] == prior_id)
    assert prior_item["body"]["content"]["stages"][0]["proposal"] is None
    note = await client.post("/api/threads/invalid-plan/messages", json={
        "expected_revision": failed["revision"], "message_id": "clarify-plan",
        "text": "Ask which person petitioned, then propose the relation.",
    })
    assert note.status_code == 200, note.text
    next_run = await client.post("/api/threads/invalid-plan/model", json=_model_run_body(
        note.json()["revision"], message_id="clarify-plan", prior=prior_id,
    ))
    assert next_run.status_code == 202, next_run.text
    stored = await database.threads.find_one({"_id": "invalid-plan"})
    inputs = stored["work"]["prepared"]["inputs"]
    assert inputs["intent"] == "Model petitioners in both documents."
    assert inputs["correction"] == "Ask which person petitioned, then propose the relation."
    assert inputs["prior_proposal"]["artifact_ref"].startswith(f"invalid-plan/{prior_id}/")
    assert inputs["prior_proposal"]["plan"] is None
    assert len(state["calls"]) == 1  # enqueue does not replay the failed provider response
