"""Cohorts bind exact private saved producers separately for each source member."""

from copy import deepcopy

import pytest
from datamodel_workflow.threads.models import ThreadScope
import yaml

from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from tests.support.modelling import (
    cq_only_recipe,
    cq_question,
    cq_response,
    plan_response,
    source_document,
)
from tests.support.modelling_actions import completion_response, run_model_worker

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
SELECTION = {"provider": "test", "model": "test"}


def preview_body(body):
    return {key: value for key, value in body.items() if key != "batch_id"}


async def saved_member_questions(model_http):
    client, service, _database, state = model_http
    state["prompt_yaml"] = cq_only_recipe()
    selectors = {}
    for document_id in ("s1", "s2"):
        identifier = f"questions-{document_id}"
        created = await client.post(
            "/api/threads/intents",
            json={
                "thread_id": identifier,
                "task": "datamodel",
                "branch": "proposal",
                "document_ids": [document_id],
                "intent": f"Question for {document_id}",
            },
        )
        assert created.status_code == 201, created.text
        queued = await client.post(
            f"/api/threads/{identifier}/model",
            json={
                "expected_revision": created.json()["revision"],
                "selection": SELECTION,
                "document_ids": [document_id],
                "intent_item_id": f"{identifier}:initial",
            },
        )
        assert queued.status_code == 202, queued.text
        state["fixtures"].append([completion_response(cq_response())])
        await run_model_worker(service, state)
        options = await client.get(
            f"/api/threads/{identifier}/saved-artifacts", params={"kind": "cqs"}
        )
        assert options.status_code == 200, options.text
        selectors[document_id] = options.json()["items"][0]["selector"]
    recipe = yaml.safe_load(bundled_modelling_prompt())
    plan = recipe["stages"][0]
    plan["inputs"] = {"cqs": "external.questions"}
    plan["messages"][-1]["template"] += "\nSelected questions: {input.cqs}"
    recipe.update(stages=[plan], external_inputs={"questions": "cqs"})
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    return {
        "batch_id": "cohort",
        "task": "datamodel",
        "branch": "proposal",
        "document_ids": ["s1", "s2"],
        "intent": "Develop each source independently",
        "selection": SELECTION,
        "member_inputs": {
            document_id: {"artifact_inputs": {"questions": selector}}
            for document_id, selector in selectors.items()
        },
    }


async def test_cohort_freezes_each_members_exact_producer_and_replays_original_inputs(
    model_http,
):
    client, service, database, state = model_http
    body = await saved_member_questions(model_http)
    preview = await client.post("/api/thread-batches/preview", json=preview_body(body))
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert [
        item["preview"]["selected_artifacts"][0]["origin"]["thread_id"]
        for item in view["items"]
    ] == ["questions-s1", "questions-s2"]
    prepared_body = {**body, "expected_prepared_sha256": view["prepared_input_sha256"]}
    queued = await client.post("/api/thread-batches", json=prepared_body)
    assert queued.status_code == 202, queued.text
    owner = ThreadScope(project_id="rg", owner_id="alice")
    original = [
        await service.repository.prepared_for(
            await service.repository.get(f"cohort_{position:03d}", owner)
        )
        for position in range(2)
    ]
    for position, document_id in enumerate(("s1", "s2")):
        frozen = original[position].inputs
        assert (
            frozen.reuse.selected_artifacts[0].origin.thread_id
            == f"questions-{document_id}"
        )
        assert [source.document.document_id for source in frozen.evidence.sources] == [
            document_id
        ]
    state["fixtures"].extend(
        [[completion_response(plan_response())], [completion_response(plan_response())]]
    )
    await run_model_worker(service, state)
    assert (await client.get("/api/thread-batches/cohort")).json()["finished"] == 2
    state["sources"]["s2"] = source_document("s2", "Changed after preparation")
    calls = len(state["preparations"])
    replay = await client.post("/api/thread-batches", json=prepared_body)
    assert replay.status_code == 202 and len(state["preparations"]) == calls
    removed_inputs = {
        key: value for key, value in prepared_body.items() if key != "member_inputs"
    }
    rejected = await client.post("/api/thread-batches", json=removed_inputs)
    assert rejected.status_code == 409 and len(state["preparations"]) == calls
    for position in range(2):
        attempt = await database.thread_items.find_one(
            {
                "thread_id": f"cohort_{position:03d}",
                "type": "attempt",
            }
        )
        assert (
            await service.repository.prepared_for(
                await service.repository.get(f"cohort_{position:03d}", owner),
                attempt["item_id"],
            )
            == original[position]
        )


async def test_cohort_rejects_wrong_member_missing_alias_foreign_owner_and_changed_preview(
    model_http,
):
    client, _service, database, state = model_http
    body = await saved_member_questions(model_http)
    preview = await client.post("/api/thread-batches/preview", json=preview_body(body))
    assert preview.status_code == 200, preview.text
    wrong_key = deepcopy(body)
    wrong_key["member_inputs"]["not-selected"] = wrong_key["member_inputs"].pop("s2")
    assert (
        await client.post("/api/thread-batches/preview", json=preview_body(wrong_key))
    ).status_code == 422
    wrong_source = deepcopy(body)
    wrong_source["member_inputs"]["s2"] = wrong_source["member_inputs"]["s1"]
    rejection = await client.post(
        "/api/thread-batches/preview", json=preview_body(wrong_source)
    )
    assert rejection.status_code == 422, rejection.text
    assert rejection.json()["detail"]["code"] == "thread.saved_artifact.source_mismatch"
    missing = deepcopy(body)
    del missing["member_inputs"]["s2"]
    rejection = await client.post(
        "/api/thread-batches/preview", json=preview_body(missing)
    )
    assert rejection.status_code == 422, rejection.text
    assert (
        rejection.json()["detail"]["code"] == "recipe.saved_artifact_bindings_mismatch"
    )
    foreign = await client.post(
        "/api/thread-batches/preview",
        json=preview_body(body),
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    changed = await client.post(
        "/api/thread-batches",
        json={
            **body,
            "intent": "A revised research question",
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert changed.status_code == 409
    assert await database.thread_batches.count_documents({}) == 0
    assert await database.threads.count_documents({"lane": "batch"}) == 0
    assert len(state["calls"]) == 2


async def test_cohort_selected_decisions_use_shared_private_lineage_loader(model_http):
    client, _service, database, state = model_http
    recipe = yaml.safe_load(bundled_modelling_prompt())
    plan = recipe["stages"][0]
    plan["inputs"] = {"cqs": "prepared.cqs"}
    plan["messages"][-1]["template"] += "\nReviewed questions: {input.cqs}"
    recipe["stages"] = [plan]
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    selected = {}
    for document_id in ("s1", "s2"):
        identifier = f"decision-{document_id}"
        created = await client.post(
            "/api/threads/intents",
            json={
                "thread_id": identifier,
                "task": "datamodel",
                "branch": "proposal",
                "document_ids": [document_id],
                "intent": f"Question for {document_id}",
            },
        )
        decision = await client.post(
            f"/api/threads/{identifier}/cq-decisions",
            json={
                "operation_id": "authored",
                "expected_revision": created.json()["revision"],
                "source_selections": [
                    {
                        "source": {
                            "kind": "intent",
                            "item_id": f"{identifier}:initial",
                        },
                        "source_question_ids": [],
                    }
                ],
                "action": "author",
                "results": [cq_question("q1", f"Who appears in {document_id}?")],
                "reason": "Record the source question.",
            },
        )
        assert decision.status_code == 200, decision.text
        selected[document_id] = {
            "cq_decision": {
                "kind": "thread_decision",
                "thread_id": identifier,
                "item_id": "authored",
            }
        }
    body = {
        "batch_id": "decisions",
        "task": "datamodel",
        "branch": "proposal",
        "document_ids": ["s1", "s2"],
        "intent": "Use reviewed question choices",
        "selection": SELECTION,
        "member_inputs": selected,
    }
    preview = await client.post("/api/thread-batches/preview", json=preview_body(body))
    assert preview.status_code == 200, preview.text
    assert [
        item["preview"]["selected_cqs"]["thread_id"] for item in preview.json()["items"]
    ] == ["decision-s1", "decision-s2"]
    foreign = await client.post(
        "/api/thread-batches/preview",
        json=preview_body(body),
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    assert await database.threads.count_documents({"lane": "batch"}) == 0
