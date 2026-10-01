"""Independent CQ execution uses the existing modelling thread and decision history."""

from __future__ import annotations

import json

import yaml

import pytest

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.modelling import cq_only_recipe, cq_response
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_authored_intent_to_cq_draft_review_and_revision(model_http) -> None:
    client, service, database, state = model_http
    thread_id = "cq-only-turn"
    thread = await start_model_thread(client, thread_id)
    authored = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            "expected_revision": thread["revision"],
            "operation_id": "authored-cqs",
            "source_selections": [
                {
                    "source": {"kind": "intent", "item_id": f"{thread_id}:initial"},
                    "source_question_ids": [],
                }
            ],
            "action": "author",
            "results": [
                {
                    "id": "q1",
                    "question": "Who petitioned?",
                    "rationale": "Identify people named in the petition.",
                    "scope": "document",
                }
            ],
            "reason": "Write the question before provider generation.",
        },
    )
    assert authored.status_code == 200, authored.text
    recipe = yaml.safe_load(cq_only_recipe())
    recipe["stages"][0]["inputs"] = {"cqs": "prepared.cqs"}
    recipe["stages"][0]["messages"][0]["template"] += (
        "\nSelected questions: {input.cqs}"
    )
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    run_body = {
        "expected_revision": authored.json()["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        "cq_decision_item_id": "authored-cqs",
    }
    omitted = await client.post(
        f"/api/threads/{thread_id}/model-preview",
        json={
            key: value
            for key, value in run_body.items()
            if key != "cq_decision_item_id"
        },
    )
    assert omitted.status_code == 422
    assert omitted.json()["detail"]["code"] == "modelling.selected_cqs_required"
    preview = await client.post(
        f"/api/threads/{thread_id}/model-preview", json=run_body
    )
    assert preview.status_code == 200, preview.text
    assert "Who petitioned?" in str(preview.json()["stages"][0]["messages"])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **run_body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    state["fixtures"].append([completion_response(cq_response())])
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    draft_id = current["current_draft"]["item_id"]
    draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": draft_id}
    )
    original_attempt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": current["current_attempt_id"],
        }
    )
    hydrated_draft = await service.repository.decode_item(draft)
    assert hydrated_draft.type == "draft"
    content = hydrated_draft.body.content.model_dump(mode="json")
    assert content["kind"] == "cqs" and content["report"]["valid"]
    assert content["selected_cq_stage_id"] == "questions"
    assert content.get("selected_model_stage_id") is None
    assert content["stages"][0]["candidate"] is None
    reviewed = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": draft_id,
            "draft_revision": 1,
            "decision": "reviewed",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    receipt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "type": "cq_review",
            "body.draft_item_id": draft_id,
        }
    )
    assert receipt["body"]["cq_stage_id"] == "questions"
    assert receipt["body"]["cq_sha256"] == json_sha256(content["stages"][0]["proposal"])
    assert receipt["body"]["output_sha256"] == json_sha256(content)
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": thread_id,
                "type": "model_review",
            }
        )
        == 0
    )
    continued = await client.post(
        f"/api/threads/{thread_id}/continue",
        json={
            "expected_revision": reviewed.json()["revision"],
        },
    )
    assert continued.status_code == 200, continued.text
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": continued.json()["revision"],
            "message_id": "cq-revision",
            "text": "Ask which named people petitioned.",
        },
    )
    assert note.status_code == 200, note.text
    next_turn = await client.post(
        f"/api/threads/{thread_id}/model-preview",
        json={
            **run_body,
            "expected_revision": note.json()["revision"],
            "intent_item_id": "cq-revision",
            "prior_draft_item_id": draft_id,
        },
    )
    assert next_turn.status_code == 200, next_turn.text
    queued_again = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **run_body,
            "expected_revision": note.json()["revision"],
            "intent_item_id": "cq-revision",
            "prior_draft_item_id": draft_id,
            "expected_prepared_sha256": next_turn.json()["prepared_input_sha256"],
        },
    )
    assert queued_again.status_code == 202, queued_again.text
    queued_thread = await service.repository.get(
        thread_id, ThreadScope(project_id="rg", owner_id="alice")
    )
    frozen = (await service.repository.prepared_for(queued_thread)).model_dump(
        mode="json"
    )
    assert (
        frozen["inputs"]["instruction"]["prior_proposal"]["artifact_ref"]
        == f"{thread_id}/{draft_id}/1"
    )
    assert (
        frozen["inputs"]["instruction"]["prior_proposal"]["cqs"]["questions"][0][
            "question"
        ]
        == "Who petitioned?"
    )
    assert frozen["inputs"]["instruction"]["prior_proposal"].get("model") is None
    revised = json.loads(cq_response())
    revised["questions"][0]["question"] = "Which named people petitioned?"
    state["fixtures"].append([completion_response(json.dumps(revised))])
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    revised_id = current["current_draft"]["item_id"]
    revised_draft = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": revised_id,
        }
    )
    hydrated_revision = await service.repository.decode_item(revised_draft)
    assert hydrated_revision.type == "draft"
    revised_content = hydrated_revision.body.content.model_dump(mode="json")
    assert revised_content["kind"] == "cqs"
    assert revised_content["stages"][0]["proposal"]["questions"][0]["question"] == (
        "Which named people petitioned?"
    )
    decision = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            "expected_revision": current["revision"],
            "operation_id": "revise-cq-source",
            "source_selections": [
                {
                    "source": {
                        "kind": "draft",
                        "item_id": revised_id,
                        "revision": 1,
                        "stage_id": "questions",
                    },
                    "source_question_ids": ["q1"],
                }
            ],
            "action": "keep",
            "results": revised["questions"],
            "reason": "Retain this revision for a later run.",
        },
    )
    assert decision.status_code == 200, decision.text
    assert await database.thread_items.find_one({"_id": draft["_id"]}) == draft
    assert (
        await database.thread_items.find_one({"_id": original_attempt["_id"]})
        == original_attempt
    )


async def test_invalid_cq_draft_can_record_changes_requested(model_http) -> None:
    client, service, database, state = model_http
    thread_id = "cq-invalid-turn"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = cq_only_recipe()
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            "expected_revision": thread["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": f"{thread_id}:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    state["fixtures"].append([completion_response('{"questions":[]}')])
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_input"
    draft_id = current["current_draft"]["item_id"]
    rejected = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": draft_id,
            "draft_revision": 1,
            "decision": "changes_requested",
        },
    )
    assert rejected.status_code == 200, rejected.text
    receipt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "type": "cq_review",
            "body.draft_item_id": draft_id,
        }
    )
    assert receipt["body"]["output_sha256"]
    assert "cq_sha256" not in receipt["body"]
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": rejected.json()["revision"],
            "message_id": "fix-invalid-cq",
            "text": "Provide a nonempty question about petitioners.",
        },
    )
    assert note.status_code == 200, note.text
    corrected = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            "expected_revision": note.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "fix-invalid-cq",
            "prior_draft_item_id": draft_id,
        },
    )
    assert corrected.status_code == 202, corrected.text
    state["fixtures"].append([completion_response(cq_response())])
    await run_model_worker(service, state)
    revised = (await client.get(f"/api/threads/{thread_id}")).json()
    assert revised["status"] == "needs_review"
    assert revised["current_draft"]["revision"] == 1
    assert revised["current_draft"]["item_id"] != draft_id
