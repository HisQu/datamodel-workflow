"""Exact CQ decisions through the scoped thread API and Mongo audit store."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
import yaml

from src.datamodel_workflow.content_hash import json_sha256, utf8_sha256
from src.datamodel_workflow.threads.cq_decisions import (
    CQDecisionRequest, load_cq_decision_item, save_cq_decision, selected_cqs_from_item,
    transform_questions,
)
from src.datamodel_workflow.corpus.models import CorpusReadAccessDenied
from src.datamodel_workflow.threads.models import ThreadScope
from tests.support.modelling_actions import saved_model_draft
from tests.support.modelling import cq_first_recipe, model_response, plan_response, search_output
from tests.support.modelling_actions import (
    completion_response, run_model_worker, saved_search_model_draft, start_model_thread,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def question(identifier: str, text: str) -> dict[str, str]:
    return {"id": identifier, "question": text, "rationale": "Research reason", "scope": "document"}


@pytest.mark.asyncio
async def test_search_backed_cq_draft_requires_current_discovered_source() -> None:
    prepared, output, discovered = await search_output()
    proposal = output.stages[0].proposal
    assert proposal is not None
    written = []

    class Items:
        async def find_one(self, query):
            if query.get("type") == "draft":
                return {"body": {"attempt_id": "attempt", "content": output.model_dump(mode="json")}}
            if query.get("type") == "attempt":
                return {"body": {"prepared": prepared.model_dump(mode="json")}}
            return None

    class Repository:
        items = Items()

        async def recover_item(self, _thread_id, _scope):
            return None

        async def get(self, _thread_id, _scope):
            return {"task": "datamodel", "branch": "proposal", "revision": 3}

        async def _record(self, *_args, **kwargs):
            written.append(kwargs["body"])
            return {"type": "cq_decision", "body": kwargs["body"]}

    service = SimpleNamespace(repository=Repository())
    scope = ThreadScope(project_id="rg", owner_id="owner")
    allowed = False

    async def check(_service, _scope, references):
        assert references == (*(
            source.document for source in prepared.inputs.sources
        ), discovered.document)
        if not allowed:
            raise CorpusReadAccessDenied("discovered source excluded")

    decision = CQDecisionRequest(
        operation_id="keep-search", source={"kind": "draft", "item_id": "draft",
                                            "revision": 1, "stage_id": output.stages[0].stage_id},
        action="keep", source_question_ids=("q1",), results=(proposal.questions[0],),
        reason="Retain the reviewed question.",
    )
    with pytest.raises(CorpusReadAccessDenied):
        await save_cq_decision(
            service, "model", scope, expected_revision=3,
            request=decision, check_frozen_sources=check,
        )
    assert written == []
    allowed = True
    saved = await save_cq_decision(
        service, "model", scope, expected_revision=3,
        request=decision, check_frozen_sources=check,
    )
    assert saved["body"]["source"]["source_sha256"]
    assert len(written) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_decision_lineage_rechecks_source_before_reuse(model_http) -> None:
    client, service, database, state = model_http
    thread_id = "cq-search-lineage"
    current, source, discovered = await saved_search_model_draft(
        client, service, database, state, thread_id,
    )
    first = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        "operation_id": "search-first", "expected_revision": current["revision"],
        "source": source, "action": "reword", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "Clarify who petitioned.",
    })
    assert first.status_code == 200, first.text
    state["excluded_sources"] = {discovered.document}
    denied = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        "operation_id": "search-second", "expected_revision": first.json()["revision"],
        "source": {"kind": "decision", "item_id": "search-first"},
        "action": "keep", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "Retain the question.",
    })
    assert denied.status_code == 403
    assert await database.thread_items.count_documents({
        "thread_id": thread_id, "type": "cq_decision",
    }) == 1
    state["excluded_sources"] = set()
    second = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        "operation_id": "search-second", "expected_revision": first.json()["revision"],
        "source": {"kind": "decision", "item_id": "search-first"},
        "action": "keep", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "Retain the question.",
    })
    assert second.status_code == 200, second.text
    recipe = cq_first_recipe()
    recipe["stages"] = recipe["stages"][1:]
    recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    next_turn = {
        "expected_revision": second.json()["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"], "intent_item_id": f"{thread_id}:initial",
        "prior_draft_item_id": source["item_id"],
        "cq_decision_item_id": "search-second",
    }
    preparations = len(state["preparations"])
    state["excluded_sources"] = {discovered.document}
    blocked = await client.post(f"/api/threads/{thread_id}/model-preview", json=next_turn)
    assert blocked.status_code == 403
    assert len(state["preparations"]) == preparations
    state["excluded_sources"] = set()
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=next_turn)
    assert preview.status_code == 200, preview.text
    state["excluded_sources"] = {discovered.document}
    refused_queue = await client.post(f"/api/threads/{thread_id}/model", json={
        **next_turn, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert refused_queue.status_code == 403
    state["excluded_sources"] = set()
    queued = await client.post(f"/api/threads/{thread_id}/model", json={
        **next_turn, "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
    })
    assert queued.status_code == 202, queued.text
    frozen = (await database.threads.find_one({"_id": thread_id}))["work"]["prepared"]
    assert discovered.document.model_dump(mode="json") in frozen["inputs"]["selected_cqs"][
        "evidence_documents"
    ]
    assert len(state["calls"]) == 1


def request(action: str, sources: tuple[str, ...], results: tuple[dict[str, str], ...]
            ) -> CQDecisionRequest:
    return CQDecisionRequest.model_validate({
        "operation_id": "decision-op", "source": {"kind": "decision", "item_id": "prior"},
        "action": action, "source_question_ids": sources,
        "results": results, "reason": "Compare the source meanings.",
    })


def test_transform_preserves_untouched_order_and_links() -> None:
    source = {"questions": [question("a", "A?"), question("b", "B?"),
                            question("c", "C?"), question("d", "D?")],
              "unresolved": ["An open question"]}
    result, links = transform_questions(source, request(
        "merge", ("b", "c"), (question("bc", "B and C?"),),
    ))
    assert [item["id"] for item in result["questions"]] == ["a", "bc", "d"]
    assert result["unresolved"] == ["An open question"]
    assert links == [
        {"source_question_id": "b", "result_question_id": "bc"},
        {"source_question_id": "c", "result_question_id": "bc"},
    ]
    split, links = transform_questions(source, request(
        "split", ("b",), (question("b1", "B1?"), question("b2", "B2?")),
    ))
    assert [item["id"] for item in split["questions"]] == ["a", "b1", "b2", "c", "d"]
    assert len(links) == 2
    deferred, links = transform_questions(source, request("defer", ("a", "b", "c", "d"), ()))
    assert deferred == {"questions": [], "unresolved": ["An open question"]}
    assert links == []
    with pytest.raises(ValueError, match="distinct"):
        transform_questions(source, request("merge", ("b", "c"), (question("a", "Collision?"),)))
    with pytest.raises(ValueError, match="exact question"):
        transform_questions(source, request("keep", ("b",), (question("b", "Changed?"),)))
    with pytest.raises(ValueError, match="distinct"):
        transform_questions(source, request(
            "split", ("b",), (question("part", "B1?"), question("part", "B2?")),
        ))


@pytest.mark.integration
@pytest.mark.asyncio
async def test_decision_replay_scope_source_chain_and_stale_rejection(model_http) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-owner")
    body = {
        "operation_id": "cq-first", "expected_revision": current["revision"],
        "source": source, "action": "reword", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "The source asks for people rather than a role.",
    }
    saved = await client.post("/api/threads/cq-owner/cq-decisions", json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["current_draft"] == current["current_draft"]
    assert saved.json()["status"] == current["status"]
    item = await database.thread_items.find_one({"thread_id": "cq-owner", "item_id": "cq-first"})
    assert item["type"] == "cq_decision"
    assert item["body"]["actor_id"] == "alice"
    assert item["body"]["source"]["collection"]["questions"][0]["question"] == "Who petitioned?"
    assert item["body"]["source"]["attempt_item_id"] == current["current_attempt_id"]
    assert item["body"]["result"]["questions"][0]["question"] == "Which people petitioned?"
    assert item["body"]["result_sha256"] == json_sha256(item["body"]["result"])
    assert item["body"]["links"] == [{"source_question_id": "q1", "result_question_id": "q1"}]
    assert item["body"]["request"] == {key: value for key, value in body.items()
                                        if key != "expected_revision"}
    assert not {"action", "results", "reason", "source_question_ids"} & item["body"].keys()
    replay = await client.post("/api/threads/cq-owner/cq-decisions", json=body)
    assert replay.status_code == 200 and replay.json()["revision"] == saved.json()["revision"]
    assert await database.thread_items.count_documents({"thread_id": "cq-owner", "type": "cq_decision"}) == 1
    changed = await client.post("/api/threads/cq-owner/cq-decisions", json={
        **body, "reason": "A different reason",
    })
    assert changed.status_code == 409
    stale = await client.post("/api/threads/cq-owner/cq-decisions", json={
        **body, "operation_id": "cq-second",
    })
    assert stale.status_code == 409
    foreign = await client.post("/api/threads/cq-owner/cq-decisions", json={
        **body, "operation_id": "cq-foreign", "expected_revision": saved.json()["revision"],
    }, headers={"x-test-owner": "bob"})
    assert foreign.status_code == 404
    assert await database.thread_items.count_documents({"thread_id": "cq-owner", "type": "cq_decision"}) == 1

    owner = ThreadScope(project_id="rg", owner_id="alice")
    exact = await load_cq_decision_item(service, "cq-owner", owner, "cq-first", branch="proposal")
    assert exact.item["sequence"] == item["sequence"]
    selected = selected_cqs_from_item(exact.item,
                                      evidence_documents=exact.evidence_documents)
    assert selected.proposal.questions[0].question == "Which people petitioned?"
    assert selected.evidence_documents
    chained = await client.post("/api/threads/cq-owner/cq-decisions", json={
        "operation_id": "cq-keep", "expected_revision": saved.json()["revision"],
        "source": {"kind": "decision", "item_id": "cq-first"},
        "action": "keep", "source_question_ids": ["q1"],
        "results": [question("q1", "Which people petitioned?")],
        "reason": "Retain this clearer wording.",
    })
    assert chained.status_code == 200, chained.text
    chain_item = await database.thread_items.find_one({"thread_id": "cq-owner", "item_id": "cq-keep"})
    assert chain_item["body"]["source"]["source_decision_sha256"] == item["body"]["result_sha256"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_initial_intent_authoring_binds_saved_text_and_replays(model_http) -> None:
    client, _service, database, _state = model_http
    thread_id = "cq-intent"
    thread = await start_model_thread(client, thread_id)
    body = {
        "operation_id": "first-cqs", "expected_revision": thread["revision"],
        "source": {"kind": "intent", "item_id": f"{thread_id}:initial"},
        "action": "author", "source_question_ids": [],
        "results": [question("petitioners", "Who petitioned?")],
        "reason": "Record the research question before requesting a draft.",
    }
    saved = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=body)
    assert saved.status_code == 200, saved.text
    item = await database.thread_items.find_one({"thread_id": thread_id, "item_id": "first-cqs"})
    source = item["body"]["source"]
    assert source["intent_text"] == "Model petitioners in both documents."
    assert source["source_sha256"] == utf8_sha256(source["intent_text"])
    initial = await database.thread_items.find_one({
        "thread_id": thread_id, "item_id": f"{thread_id}:initial",
    })
    assert source["intent_sequence"] == initial["sequence"]
    assert source["collection"] == {"questions": [], "unresolved": []}
    assert item["body"]["result"]["questions"] == body["results"]
    assert item["body"]["links"] == []
    selected = selected_cqs_from_item(item)
    assert selected.proposal.questions[0].question == "Who petitioned?"
    assert "evidence_documents" not in selected.model_dump(mode="json")
    replay = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=body)
    assert replay.status_code == 200
    assert replay.json()["revision"] == saved.json()["revision"]
    assert await database.thread_items.count_documents({"thread_id": thread_id,
                                                         "type": "cq_decision"}) == 1
    invalid = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        **body, "operation_id": "other-cqs", "expected_revision": saved.json()["revision"],
        "source": {"kind": "intent", "item_id": "other-message"},
    })
    assert invalid.status_code == 422
    foreign = await client.post(f"/api/threads/{thread_id}/cq-decisions", json={
        **body, "operation_id": "foreign-cqs", "expected_revision": saved.json()["revision"],
    }, headers={"x-test-owner": "bob"})
    assert foreign.status_code == 404


@pytest.mark.integration
@pytest.mark.asyncio
async def test_decision_rejects_invalid_source_and_empty_result_cannot_generate(model_http) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-empty")
    revision = current["revision"]
    wrong_stage = await client.post("/api/threads/cq-empty/cq-decisions", json={
        "operation_id": "wrong-stage", "expected_revision": revision,
        "source": {**source, "stage_id": "missing"}, "action": "retire",
        "source_question_ids": ["q1"], "results": [], "reason": "Out of scope.",
    })
    assert wrong_stage.status_code == 422
    assert await database.thread_items.count_documents({"thread_id": "cq-empty", "type": "cq_decision"}) == 0
    retired = await client.post("/api/threads/cq-empty/cq-decisions", json={
        "operation_id": "all-retired", "expected_revision": revision,
        "source": source, "action": "retire", "source_question_ids": ["q1"],
        "results": [], "reason": "The question does not apply.",
    })
    assert retired.status_code == 200, retired.text
    item = await database.thread_items.find_one({"thread_id": "cq-empty", "item_id": "all-retired"})
    assert item["body"]["result"] == {"questions": [], "unresolved": []}
    with pytest.raises(ValueError):
        selected_cqs_from_item(item)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_decisions_only_reserve_one_revision(model_http) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-race")
    base = {
        "expected_revision": current["revision"], "source": source,
        "action": "reword", "source_question_ids": ["q1"],
        "results": [question("q1", "Which petitioner is named?")],
        "reason": "Record the named person.",
    }
    first, second = await asyncio.gather(*(
        client.post("/api/threads/cq-race/cq-decisions", json={
            **base, "operation_id": operation_id,
        }) for operation_id in ("race-a", "race-b")
    ))
    assert sorted((first.status_code, second.status_code)) == [200, 409]
    assert await database.thread_items.count_documents({
        "thread_id": "cq-race", "type": "cq_decision",
    }) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_retry_recovers_reserved_decision_after_interrupted_audit_write(model_http, monkeypatch) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-recover")
    body = {
        "operation_id": "recover-op", "expected_revision": current["revision"],
        "source": source, "action": "reword", "source_question_ids": ["q1"],
        "results": [question("q1", "Which petitioner is named?")],
        "reason": "Clarify the named person.",
    }
    original = service.repository.recover_item

    async def interrupted(thread_id, owner):
        thread = await service.repository.get(thread_id, owner)
        pending = thread.get("pending_item")
        if pending is not None and pending["item_id"] == "recover-op":
            raise RuntimeError("simulated crash after CAS reservation")
        await original(thread_id, owner)

    monkeypatch.setattr(service.repository, "recover_item", interrupted)
    with pytest.raises(RuntimeError, match="simulated crash"):
        await client.post("/api/threads/cq-recover/cq-decisions", json=body)
    monkeypatch.setattr(service.repository, "recover_item", original)
    replay = await client.post("/api/threads/cq-recover/cq-decisions", json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json()["revision"] == current["revision"] + 1
    assert await database.thread_items.count_documents({
        "thread_id": "cq-recover", "type": "cq_decision",
    }) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_midrun_decision_keeps_frozen_queued_attempt(model_http) -> None:
    client, service, database, state = model_http
    first, source = await saved_model_draft(client, service, state, "cq-midrun")
    note = await client.post("/api/threads/cq-midrun/messages", json={
        "expected_revision": first["revision"], "message_id": "midrun-note",
        "text": "Revise the draft after the current plan.",
    })
    assert note.status_code == 200, note.text
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append([completion_response(plan_response()), completion_response(model_response())])
    queued = await client.post("/api/threads/cq-midrun/model", json={
        "expected_revision": note.json()["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"], "intent_item_id": "midrun-note",
        "prior_draft_item_id": source["item_id"],
    })
    assert queued.status_code == 202, queued.text
    before = await database.threads.find_one({"_id": "cq-midrun"})
    decision = await client.post("/api/threads/cq-midrun/cq-decisions", json={
        "operation_id": "midrun-cq", "expected_revision": queued.json()["revision"],
        "source": source, "action": "reword", "source_question_ids": ["q1"],
        "results": [question("q1", "Which petitioners are named?")],
        "reason": "Explore wording for a later attempt.",
    })
    assert decision.status_code == 200, decision.text
    after = await database.threads.find_one({"_id": "cq-midrun"})
    assert after["work"] == before["work"]
    assert after["current_attempt_id"] == before["current_attempt_id"]
    assert after["current_draft"] == before["current_draft"]
    await run_model_worker(service, state)
    finished = (await client.get("/api/threads/cq-midrun")).json()
    assert finished["status"] == "needs_review"
    assert finished["current_draft"]["item_id"] != source["item_id"]
    assert await database.thread_items.count_documents({
        "thread_id": "cq-midrun", "type": "cq_decision",
    }) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_explicit_cq_stage_source_uses_its_own_exact_questions(model_http) -> None:
    client, service, database, state = model_http
    state["prompt_yaml"] = yaml.safe_dump(cq_first_recipe())
    thread = await start_model_thread(client, "cq-stage")
    plan = json.loads(plan_response())
    cqs = {"questions": plan["questions"], "unresolved": ["How sure is the source?"]}
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append([
        completion_response(json.dumps(cqs)),
        completion_response(plan_response()), completion_response(model_response()),
    ])
    queued = await client.post("/api/threads/cq-stage/model", json={
        "expected_revision": thread["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"], "intent_item_id": "cq-stage:initial",
    })
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get("/api/threads/cq-stage")).json()
    source = {"kind": "draft", "item_id": current["current_draft"]["item_id"],
              "revision": current["current_draft"]["revision"], "stage_id": "questions"}
    saved = await client.post("/api/threads/cq-stage/cq-decisions", json={
        "operation_id": "cq-from-cq", "expected_revision": current["revision"],
        "source": source, "action": "reword", "source_question_ids": ["q1"],
        "results": [question("q1", "Which person petitioned?")],
        "reason": "Narrow the wording.",
    })
    assert saved.status_code == 200, saved.text
    item = await database.thread_items.find_one({"thread_id": "cq-stage", "item_id": "cq-from-cq"})
    assert item["body"]["source"]["proposal_kind"] == "cq"
    assert item["body"]["result"]["unresolved"] == ["How sure is the source?"]
