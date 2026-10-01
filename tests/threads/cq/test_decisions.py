"""Exact CQ decisions through the scoped thread API and Mongo audit store."""

from __future__ import annotations

import asyncio
import json
from copy import deepcopy

import pytest
from datamodel_workflow.core.errors import IntegrityViolation
import yaml

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.threads.cq import (
    load_cq_decision_item,
    selected_cqs_from_item,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.records import stored_item
from datamodel_workflow.generation.prompts import bundled_cq_prompt
from tests.support.modelling_actions import saved_model_draft
from tests.support.modelling import cq_first_recipe, model_response, plan_response
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)

from tests.support.modelling import cq_question as question

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_decision_replay_scope_source_chain_and_stale_rejection(
    model_http,
) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-owner")
    body = {
        "operation_id": "cq-first",
        "expected_revision": current["revision"],
        "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
        "action": "reword",
        "results": [question("q1", "Which people petitioned?")],
        "reason": "The source asks for people rather than a role.",
    }
    saved = await client.post("/api/threads/cq-owner/cq-decisions", json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["current_draft"] == current["current_draft"]
    assert saved.json()["status"] == current["status"]
    item = await database.thread_items.find_one(
        {"thread_id": "cq-owner", "item_id": "cq-first"}
    )
    assert item["type"] == "cq_decision"
    assert item["body"]["actor_id"] == "alice"
    assert (
        item["body"]["sources"][0]["collection"]["questions"][0]["question"]
        == "Who petitioned?"
    )
    assert (
        item["body"]["sources"][0]["attempt_item_id"] == current["current_attempt_id"]
    )
    assert (
        item["body"]["result"]["questions"][0]["question"] == "Which people petitioned?"
    )
    assert item["body"]["result_sha256"] == json_sha256(item["body"]["result"])
    assert item["body"]["links"] == [
        {
            "source_selection_index": 0,
            "source_question_id": "q1",
            "result_question_id": "q1",
        }
    ]
    assert item["body"]["request"] == {
        key: value for key, value in body.items() if key != "expected_revision"
    }
    assert (
        not {"action", "results", "reason", "source_question_ids"} & item["body"].keys()
    )
    replay = await client.post("/api/threads/cq-owner/cq-decisions", json=body)
    assert (
        replay.status_code == 200
        and replay.json()["revision"] == saved.json()["revision"]
    )
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "cq-owner", "type": "cq_decision"}
        )
        == 1
    )
    changed = await client.post(
        "/api/threads/cq-owner/cq-decisions",
        json={
            **body,
            "reason": "A different reason",
        },
    )
    assert changed.status_code == 409
    stale = await client.post(
        "/api/threads/cq-owner/cq-decisions",
        json={
            **body,
            "operation_id": "cq-second",
        },
    )
    assert stale.status_code == 409
    foreign = await client.post(
        "/api/threads/cq-owner/cq-decisions",
        json={
            **body,
            "operation_id": "cq-foreign",
            "expected_revision": saved.json()["revision"],
        },
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "cq-owner", "type": "cq_decision"}
        )
        == 1
    )

    owner = ThreadScope(project_id="rg", owner_id="alice")
    exact = await load_cq_decision_item(
        service, "cq-owner", owner, "cq-first", branch="proposal"
    )
    assert exact.item.sequence == item["sequence"]
    selected = selected_cqs_from_item(
        exact.item, evidence_documents=exact.evidence_documents
    )
    assert selected.proposal.questions[0].question == "Which people petitioned?"
    assert selected.evidence_documents
    chained = await client.post(
        "/api/threads/cq-owner/cq-decisions",
        json={
            "operation_id": "cq-keep",
            "expected_revision": saved.json()["revision"],
            "source_selections": [
                {
                    "source": {"kind": "decision", "item_id": "cq-first"},
                    "source_question_ids": ["q1"],
                }
            ],
            "action": "keep",
            "results": [question("q1", "Which people petitioned?")],
            "reason": "Retain this clearer wording.",
        },
    )
    assert chained.status_code == 200, chained.text
    chain_item = await database.thread_items.find_one(
        {"thread_id": "cq-owner", "item_id": "cq-keep"}
    )
    assert (
        chain_item["body"]["sources"][0]["source_decision_sha256"]
        == item["body"]["result_sha256"]
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_initial_intent_authoring_binds_saved_text_and_replays(
    model_http,
) -> None:
    client, _service, database, _state = model_http
    thread_id = "cq-intent"
    thread = await start_model_thread(client, thread_id)
    body = {
        "operation_id": "first-cqs",
        "expected_revision": thread["revision"],
        "source_selections": [
            {
                "source": {"kind": "intent", "item_id": f"{thread_id}:initial"},
                "source_question_ids": [],
            }
        ],
        "action": "author",
        "results": [question("petitioners", "Who petitioned?")],
        "reason": "Record the research question before requesting a draft.",
    }
    saved = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=body)
    assert saved.status_code == 200, saved.text
    item = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": "first-cqs"}
    )
    source = item["body"]["sources"][0]
    assert source["intent_text"] == "Model petitioners in both documents."
    assert source["source_sha256"] == utf8_sha256(source["intent_text"])
    initial = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": f"{thread_id}:initial",
        }
    )
    assert source["intent_sequence"] == initial["sequence"]
    assert source["collection"] == {"questions": [], "unresolved": []}
    assert item["body"]["result"]["questions"] == body["results"]
    assert item["body"]["links"] == []
    selected = selected_cqs_from_item(stored_item(item))
    assert selected.proposal.questions[0].question == "Who petitioned?"
    assert "evidence_documents" not in selected.model_dump(mode="json")
    replay = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=body)
    assert replay.status_code == 200
    assert replay.json()["revision"] == saved.json()["revision"]
    assert (
        await database.thread_items.count_documents(
            {"thread_id": thread_id, "type": "cq_decision"}
        )
        == 1
    )
    invalid = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            **body,
            "operation_id": "other-cqs",
            "expected_revision": saved.json()["revision"],
            "source_selections": [
                {
                    "source": {"kind": "intent", "item_id": "other-message"},
                    "source_question_ids": [],
                }
            ],
        },
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "cq.source.intent_invalid"
    foreign = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            **body,
            "operation_id": "foreign-cqs",
            "expected_revision": saved.json()["revision"],
        },
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404


@pytest.mark.integration
@pytest.mark.asyncio
async def test_decision_rejects_invalid_source_and_empty_result_cannot_generate(
    model_http,
) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-empty")
    revision = current["revision"]
    wrong_stage = await client.post(
        "/api/threads/cq-empty/cq-decisions",
        json={
            "operation_id": "wrong-stage",
            "expected_revision": revision,
            "source_selections": [
                {
                    "source": {**source, "stage_id": "missing"},
                    "source_question_ids": ["q1"],
                }
            ],
            "action": "retire",
            "results": [],
            "reason": "Out of scope.",
        },
    )
    assert wrong_stage.status_code == 422
    assert wrong_stage.json()["detail"]["code"] == "thread.saved_artifact.stage_missing"
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "cq-empty", "type": "cq_decision"}
        )
        == 0
    )
    retired = await client.post(
        "/api/threads/cq-empty/cq-decisions",
        json={
            "operation_id": "all-retired",
            "expected_revision": revision,
            "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
            "action": "retire",
            "results": [],
            "reason": "The question does not apply.",
        },
    )
    assert retired.status_code == 200, retired.text
    item = await database.thread_items.find_one(
        {"thread_id": "cq-empty", "item_id": "all-retired"}
    )
    assert item["body"]["result"] == {"questions": [], "unresolved": []}
    with pytest.raises(IntegrityViolation) as failure:
        selected_cqs_from_item(stored_item(item))
    assert failure.value.code == "integrity_violation"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_decisions_only_reserve_one_revision(model_http) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-race")
    base = {
        "expected_revision": current["revision"],
        "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
        "action": "reword",
        "results": [question("q1", "Which petitioner is named?")],
        "reason": "Record the named person.",
    }
    first, second = await asyncio.gather(
        *(
            client.post(
                "/api/threads/cq-race/cq-decisions",
                json={
                    **base,
                    "operation_id": operation_id,
                },
            )
            for operation_id in ("race-a", "race-b")
        )
    )
    assert sorted((first.status_code, second.status_code)) == [200, 409]
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "cq-race",
                "type": "cq_decision",
            }
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_retry_recovers_reserved_decision_after_interrupted_audit_write(
    model_http, monkeypatch
) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "cq-recover")
    body = {
        "operation_id": "recover-op",
        "expected_revision": current["revision"],
        "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
        "action": "reword",
        "results": [question("q1", "Which petitioner is named?")],
        "reason": "Clarify the named person.",
    }
    original = service.repository.recover_item

    async def interrupted(thread_id, owner):
        thread = await service.repository.get(thread_id, owner)
        pending = thread.pending_item
        if pending is not None and pending.item_id == "recover-op":
            raise RuntimeError("simulated crash after CAS reservation")
        await original(thread_id, owner)

    monkeypatch.setattr(service.repository, "recover_item", interrupted)
    failure = await client.post("/api/threads/cq-recover/cq-decisions", json=body)
    assert failure.status_code == 500
    assert failure.json()["detail"]["code"] == "internal_error"
    assert "simulated crash" not in failure.text
    monkeypatch.setattr(service.repository, "recover_item", original)
    replay = await client.post("/api/threads/cq-recover/cq-decisions", json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json()["revision"] == current["revision"] + 1
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "cq-recover",
                "type": "cq_decision",
            }
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_midrun_decision_keeps_frozen_queued_attempt(model_http) -> None:
    client, service, database, state = model_http
    first, source = await saved_model_draft(client, service, state, "cq-midrun")
    note = await client.post(
        "/api/threads/cq-midrun/messages",
        json={
            "expected_revision": first["revision"],
            "message_id": "midrun-note",
            "text": "Revise the draft after the current plan.",
        },
    )
    assert note.status_code == 200, note.text
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append(
        [completion_response(plan_response()), completion_response(model_response())]
    )
    queued = await client.post(
        "/api/threads/cq-midrun/model",
        json={
            "expected_revision": note.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "midrun-note",
            "prior_draft_item_id": source["item_id"],
        },
    )
    assert queued.status_code == 202, queued.text
    before = await database.threads.find_one({"_id": "cq-midrun"})
    decision = await client.post(
        "/api/threads/cq-midrun/cq-decisions",
        json={
            "operation_id": "midrun-cq",
            "expected_revision": queued.json()["revision"],
            "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
            "action": "reword",
            "results": [question("q1", "Which petitioners are named?")],
            "reason": "Explore wording for a later attempt.",
        },
    )
    assert decision.status_code == 200, decision.text
    after = await database.threads.find_one({"_id": "cq-midrun"})
    assert after["work"] == before["work"]
    assert after["current_attempt_id"] == before["current_attempt_id"]
    assert after["current_draft"] == before["current_draft"]
    await run_model_worker(service, state)
    finished = (await client.get("/api/threads/cq-midrun")).json()
    assert finished["status"] == "needs_review"
    assert finished["current_draft"]["item_id"] != source["item_id"]
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "cq-midrun",
                "type": "cq_decision",
            }
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_explicit_cq_stage_source_uses_its_own_exact_questions(
    model_http,
) -> None:
    client, service, database, state = model_http
    state["prompt_yaml"] = yaml.safe_dump(cq_first_recipe())
    thread = await start_model_thread(client, "cq-stage")
    plan = json.loads(plan_response())
    cqs = {"questions": plan["questions"], "unresolved": ["How sure is the source?"]}
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append(
        [
            completion_response(json.dumps(cqs)),
            completion_response(plan_response()),
            completion_response(model_response()),
        ]
    )
    queued = await client.post(
        "/api/threads/cq-stage/model",
        json={
            "expected_revision": thread["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "cq-stage:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get("/api/threads/cq-stage")).json()
    source = {
        "kind": "draft",
        "item_id": current["current_draft"]["item_id"],
        "revision": current["current_draft"]["revision"],
        "stage_id": "questions",
    }
    saved = await client.post(
        "/api/threads/cq-stage/cq-decisions",
        json={
            "operation_id": "cq-from-cq",
            "expected_revision": current["revision"],
            "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
            "action": "reword",
            "results": [question("q1", "Which person petitioned?")],
            "reason": "Narrow the wording.",
        },
    )
    assert saved.status_code == 200, saved.text
    item = await database.thread_items.find_one(
        {"thread_id": "cq-stage", "item_id": "cq-from-cq"}
    )
    assert item["body"]["sources"][0]["proposal_kind"] == "cq"
    assert item["body"]["result"]["unresolved"] == ["How sure is the source?"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multi_source_merge_is_atomic_and_explicitly_bound_to_next_attempt(
    model_http,
) -> None:
    client, service, database, state = model_http
    recipe = yaml.safe_load(bundled_cq_prompt())
    first = recipe["stages"][0]
    second = deepcopy(first)
    second.update(id="comparison", inputs={"cqs": first["id"]})
    second["messages"].append(
        {"role": "user", "template": "Consider these questions: {input.cqs}"}
    )
    recipe.update(schema_version=2, stages=[first, second])
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    base = {
        "questions": [question("q1", "Who petitioned?"), question("q_keep", "When?")],
        "unresolved": ["Dates may be approximate."],
    }
    comparison = {
        "questions": [
            question("q1", "Who received the petition?"),
            question("q_omit", "Was it granted?"),
        ],
        "unresolved": [],
    }
    state["fixtures"].append(
        [completion_response(json.dumps(value)) for value in (base, comparison)]
    )
    thread_id = "cq-multiple-sources"
    initial = await start_model_thread(client, thread_id)
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            "expected_revision": initial["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": f"{thread_id}:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    draft = current["current_draft"]
    old_attempt = await database.thread_items.find_one(
        {"item_id": current["current_attempt_id"]}
    )
    sources = [
        {
            "kind": "draft",
            "item_id": draft["item_id"],
            "revision": draft["revision"],
            "stage_id": stage["id"],
        }
        for stage in (first, second)
    ]
    merged_question = question("q_merged", "Who petitioned whom?")
    request = {
        "operation_id": "merge-two-stages",
        "expected_revision": current["revision"],
        "action": "merge",
        "results": [merged_question],
        "reason": "Study both roles together.",
        "source_selections": [
            {"source": source, "source_question_ids": ["q1"]} for source in sources
        ],
    }
    missing = deepcopy(request)
    missing["source_selections"][1]["source"]["stage_id"] = "missing"
    rejected = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=missing)
    assert rejected.status_code == 422, rejected.text
    assert rejected.json()["detail"]["code"] == "thread.saved_artifact.stage_missing"
    assert (
        await database.thread_items.count_documents(
            {"thread_id": thread_id, "type": "cq_decision"}
        )
        == 0
    )
    saved = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=request)
    assert saved.status_code == 200, saved.text
    item = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": "merge-two-stages"}
    )
    assert [source["collection"] for source in item["body"]["sources"]] == [
        base,
        comparison,
    ]
    assert item["body"]["result"] == {
        "questions": [merged_question, base["questions"][1]],
        "unresolved": base["unresolved"],
    }
    assert item["body"]["links"] == [
        {
            "source_selection_index": index,
            "source_question_id": "q1",
            "result_question_id": "q_merged",
        }
        for index in (0, 1)
    ]
    plan_recipe = cq_first_recipe()
    plan_recipe["stages"] = plan_recipe["stages"][1:]
    plan_recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(plan_recipe, sort_keys=False)
    next_attempt = {
        "expected_revision": saved.json()["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        "prior_draft_item_id": draft["item_id"],
        "cq_decision_item_id": "merge-two-stages",
    }
    preview = await client.post(
        f"/api/threads/{thread_id}/model-preview", json=next_attempt
    )
    assert preview.status_code == 200, preview.text
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **next_attempt,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.get(
                thread_id, ThreadScope(project_id="rg", owner_id="alice")
            ),
        )
    ).model_dump(mode="json")
    assert (
        frozen["inputs"]["reuse"]["selected_cqs"]["result_sha256"]
        == item["body"]["result_sha256"]
    )
    assert (
        frozen["inputs"]["reuse"]["selected_cqs"]["proposal"] == item["body"]["result"]
    )
    assert (
        await database.thread_items.find_one({"_id": old_attempt["_id"]}) == old_attempt
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_malformed_singular_saved_decision_replay_is_rejected_without_rewrite(
    model_http,
) -> None:
    client, service, database, _state = model_http
    thread_id = "legacy-cq"
    current = await start_model_thread(client, thread_id)
    request = {
        "operation_id": "authored-cq",
        "expected_revision": current["revision"],
        "action": "author",
        "source_selections": [
            {
                "source": {"kind": "intent", "item_id": f"{thread_id}:initial"},
                "source_question_ids": [],
            }
        ],
        "results": [question("q1", "Who petitioned?")],
        "reason": "Record the initial research intent.",
    }
    saved = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=request)
    assert saved.status_code == 200, saved.text
    identity = {"thread_id": thread_id, "item_id": "authored-cq"}
    item = await database.thread_items.find_one(identity)
    legacy = deepcopy(item["body"])
    legacy["source"] = legacy.pop("sources")[0]
    legacy["request"].update(legacy["request"].pop("source_selections")[0])
    await database.thread_items.update_one(identity, {"$set": {"body": legacy}})
    replay = await client.post(f"/api/threads/{thread_id}/cq-decisions", json=request)
    assert replay.status_code == 500, replay.text
    assert replay.json()["detail"]["code"] == "integrity_violation"
    assert (await database.thread_items.find_one(identity))["body"] == legacy
    assert (
        await database.thread_items.count_documents(
            {"thread_id": thread_id, "type": "cq_decision"}
        )
        == 1
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await load_cq_decision_item(
            service,
            thread_id,
            ThreadScope(project_id="rg", owner_id="alice"),
            "authored-cq",
            branch="proposal",
        )
    assert rejection.value.code == "integrity_violation"
