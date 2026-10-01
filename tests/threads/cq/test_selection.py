"""A selected CQ decision freezes into a new attempt without rewriting history."""

from __future__ import annotations

import json

import pytest
import yaml

from tests.support.modelling import cq_first_recipe, model_response, plan_response
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    saved_model_draft,
    start_model_thread,
)

from datamodel_workflow.threads.models import ThreadScope

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_selected_decision_is_explicit_frozen_and_reusable_after_compaction(
    model_http,
):
    client, service, database, state = model_http
    thread_id = "selected-cqs"
    current, source = await saved_model_draft(client, service, state, thread_id)
    original_draft = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": source["item_id"],
        }
    )
    original_attempt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": current["current_attempt_id"],
        }
    )
    question = {
        "id": "q1",
        "question": "Which named people petitioned?",
        "rationale": "Distinguish named petitioners from other people.",
        "scope": "document",
    }
    saved = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            "operation_id": "cq-names",
            "expected_revision": current["revision"],
            "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
            "action": "reword",
            "results": [question],
            "reason": "Restrict this question to named people.",
        },
    )
    assert saved.status_code == 200, saved.text
    current = saved.json()
    body = {
        "expected_revision": current["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        "prior_draft_item_id": source["item_id"],
        "cq_decision_item_id": "cq-names",
    }

    # Saving a decision does not activate it or silently rewrite the saved recipe.
    incompatible = await client.post(
        f"/api/threads/{thread_id}/model-preview", json=body
    )
    assert incompatible.status_code == 422, incompatible.text
    assert (
        incompatible.json()["detail"]["code"]
        == "modelling.terminal_model_cqs_unconsumed"
    )
    recipe = cq_first_recipe()
    recipe["stages"] = recipe["stages"][1:]
    recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    initial = await start_model_thread(client, "omitted-cqs")
    omitted = await client.post(
        "/api/threads/omitted-cqs/model-preview",
        json={
            "expected_revision": initial["revision"],
            "selection": body["selection"],
            "document_ids": body["document_ids"],
            "intent_item_id": "omitted-cqs:initial",
        },
    )
    assert omitted.status_code == 422
    assert omitted.json()["detail"]["code"] == "modelling.selected_cqs_required"
    foreign = await client.post(
        f"/api/threads/{thread_id}/model-preview",
        json=body,
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert question["question"] in str(view["stages"][0]["messages"])
    assert len(state["calls"]) == 1

    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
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
    selected = frozen["inputs"]["reuse"]["selected_cqs"]
    assert selected["decision_item_id"] == "cq-names"
    assert selected["proposal"]["questions"] == [question]
    assert (
        frozen["inputs"]["instruction"]["correction"]
        == "Restrict this question to named people."
    )
    plan = json.loads(plan_response())
    plan["questions"] = [question]
    state["fixtures"].append(
        [
            completion_response(json.dumps(plan)),
            completion_response(model_response()),
        ]
    )
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_review", current
    assert (
        await database.thread_items.find_one({"_id": original_draft["_id"]})
        == original_draft
    )
    assert (
        await database.thread_items.find_one({"_id": original_attempt["_id"]})
        == original_attempt
    )

    # Reusing an already-consumed decision alone is not a new instruction.
    body.update(
        expected_revision=current["revision"],
        prior_draft_item_id=current["current_draft"]["item_id"],
    )
    repeated = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert repeated.status_code == 422
    assert repeated.json()["detail"]["code"] == "thread.modelling.correction_required"
    later = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json={
            "operation_id": "cq-confirm",
            "expected_revision": current["revision"],
            "source_selections": [
                {
                    "source": {"kind": "decision", "item_id": "cq-names"},
                    "source_question_ids": ["q1"],
                }
            ],
            "action": "keep",
            "results": [question],
            "reason": "Retain these questions after inspecting the generated model.",
        },
    )
    assert later.status_code == 200, later.text
    compacted = await client.post(
        f"/api/threads/{thread_id}/compact",
        json={
            "expected_revision": later.json()["revision"],
            "operation_id": "compact-cqs",
        },
    )
    assert compacted.status_code == 200, compacted.text
    body.update(
        expected_revision=compacted.json()["revision"], cq_decision_item_id="cq-confirm"
    )
    after = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert after.status_code == 200, after.text
    assert after.json()["prepared_input_sha256"] != view["prepared_input_sha256"]
    stale = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert stale.status_code == 409
    assert (
        await service.repository.prepared_for(
            await service.repository.get(
                thread_id, ThreadScope(project_id="rg", owner_id="alice")
            )
        )
    ).model_dump(mode="json") == frozen
    assert len(state["calls"]) == 2
