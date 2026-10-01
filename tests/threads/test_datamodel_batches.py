"""Composed datamodel cohorts reuse frozen child threads and independent reviews."""

from __future__ import annotations

import json

import pytest
import yaml

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.prompts import (
    PromptSource,
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.generation.starters import build_starters
from datamodel_workflow.threads.config import WorkflowConfig
from datamodel_workflow.threads.batch_inputs import BatchPreparationRequest
from datamodel_workflow.threads.batches import BatchService
from datamodel_workflow.threads.modelling import review_modelling
from tests.support.batches import request, scope
from tests.support.modelling import (
    SOURCE as MODEL_SOURCE,
    model_response,
    plan_response,
)
from tests.support.modelling_actions import completion_response, run_model_worker

pytest_plugins = ("tests.support.mongo", "tests.support.batches")


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("task", ("annotation", "extraction"))
async def test_cohort_preview_rejects_non_datamodel_tasks_before_preparation(
    batch_env, task
):
    env = batch_env
    body = {
        key: value
        for key, value in request("wrong_preview").items()
        if key != "batch_id"
    }
    body["task"] = task
    if task == "extraction":
        body.update(
            model_draft=env.draft.model_dump(mode="json"),
            candidate_sha256=env.candidate.candidate_sha256,
        )

    async def prepare(*_args):
        raise AssertionError("unsupported preview must not prepare a child")

    batch = BatchService(env.service, max_batch_documents=20)
    with pytest.raises(InvalidRequest) as rejection:
        await batch.preview(
            scope(), BatchPreparationRequest.model_validate(body), prepare
        )
    assert rejection.value.code == "thread.batch.datamodel_required"
    response = await env.client.post("/api/thread-batches/preview", json=body)
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "thread.batch.datamodel_required"
    assert env.prepared_calls == env.model_calls == env.extraction_calls == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_cohort_preview_freezes_independent_children_and_replays(
    batch_env,
):
    env = batch_env
    body = {**request("model_batch"), "task": "datamodel"}
    preview = await env.client.post(
        "/api/thread-batches/preview",
        json={key: value for key, value in body.items() if key != "batch_id"},
    )
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert view["task"] == "datamodel"
    assert [item["document_id"] for item in view["items"]] == ["source1", "source2"]
    assert [item["preview"]["sources"][0]["document_id"] for item in view["items"]] == [
        "source1",
        "source2",
    ]
    assert all(len(item["preview"]["sources"]) == 1 for item in view["items"])
    assert (
        len({item["preview"]["prepared_input_sha256"] for item in view["items"]}) == 2
    )
    assert len(view["prepared_input_sha256"]) == 64
    assert await env.db.thread_batches.find_one({"_id": "model_batch"}) is None

    started = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert started.status_code == 202, started.text
    assert started.json()["finished"] == 0
    assert env.frozen_calls == [("source1", "source2")]
    for position, document_id in enumerate(body["document_ids"]):
        child = await env.repository.get(f"model_batch_{position:03d}", scope())
        assert child.task == "datamodel" and child.lane == "batch"
        assert [item.document_id for item in child.documents] == [document_id]
        prepared = await env.repository.prepared_for(child)
        assert prepared.kind == "datamodel"
        assert (await env.repository.prepared_for(child)).prompt_sha256 == view[
            "items"
        ][position]["preview"]["prompt"]["sha256"]
    replay = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert replay.status_code == 202
    assert env.model_calls == ["source1", "source2", "source1", "source2"]
    assert env.frozen_calls == [("source1", "source2")]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_saved_ner_opa_cohort_runs_two_independent_reviewable_models(batch_env):
    env = batch_env
    annotation_source = PromptSource(
        repository="HisQu/Prompts",
        commit_sha="a" * 40,
        path="prompts/rg_annotation_v1.yaml",
        scope="default",
    )
    starter = next(
        item
        for item in build_starters(
            MODEL_SOURCE,
            bundled_modelling_prompt(),
            (annotation_source, bundled_annotation_prompt()),
        )
        if item.id == "rg_ner_opa_v2"
    )
    saved_yaml = yaml.safe_dump(
        starter.prompt_set.model_dump(mode="json"), sort_keys=False, allow_unicode=True
    )
    choice = {"owner_id": "alice", "set_id": starter.id, "commit_sha": "e" * 40}
    env.saved_model_prompts[("alice", starter.id, "e" * 40)] = saved_yaml
    body = {**request("ner_opa_cohort"), "task": "datamodel", "personal_prompt": choice}

    preview = await env.client.post(
        "/api/thread-batches/preview",
        json={key: value for key, value in body.items() if key != "batch_id"},
    )
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert len(view["items"]) == 2
    assert all(
        [stage["parser"] for stage in item["preview"]["stages"]]
        == [
            "annotation",
            "plan",
            "model",
        ]
        for item in view["items"]
    )
    started = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert started.status_code == 202, started.text
    for position in range(2):
        child = await env.repository.get(f"ner_opa_cohort_{position:03d}", scope())
        prepared = await env.repository.prepared_for(child)
        assert prepared.prompt_yaml == saved_yaml
        assert prepared.prompt_source.scope == "personal"

    evidence = json.loads(model_response())["evidence"][0]
    state = {
        "fixtures": [
            [
                completion_response(
                    f'Header:\nEntities: [Person: "Person {document_id}"]\nSubentries:\n'
                ),
                completion_response(plan_response()),
                completion_response(
                    model_response(
                        evidence=[
                            {
                                **evidence,
                                "source_id": document_id,
                                "start": 0,
                                "end": 6,
                                "quote": "Person",
                            }
                        ]
                    )
                ),
            ]
            for document_id in body["document_ids"]
        ],
        "calls": [],
    }
    await run_model_worker(env.service, state)
    assert len(state["calls"]) == 2
    calls_by_source = {
        next(
            document_id
            for document_id in body["document_ids"]
            if f"Person {document_id}" in str(calls[0].messages)
        ): calls
        for calls in state["calls"]
    }
    assert set(calls_by_source) == set(body["document_ids"])
    for position, document_id in enumerate(body["document_ids"]):
        calls = calls_by_source[document_id]
        assert len(calls) == 3
        assert f"Person {document_id}" in str(calls[0].messages)
        assert f'"value": "Person {document_id}"' in str(calls[1].messages)
        other_id = body["document_ids"][1 - position]
        assert f'"value": "Person {other_id}"' not in str(calls[1].messages)
        assert "Who petitioned?" in str(calls[2].messages)
        assert "The documents name petitioners" in str(calls[2].messages)
        child_id = f"ner_opa_cohort_{position:03d}"
        child = await env.repository.get(child_id, scope())
        draft = await env.db.thread_items.find_one(
            {
                "thread_id": child_id,
                "type": "draft",
            }
        )
        assert child.status == "needs_review", draft["body"]["content"]["report"]
        assert child.current_draft is not None
        assert (
            await env.db.thread_items.count_documents(
                {
                    "thread_id": child_id,
                    "type": "draft",
                }
            )
            == 1
        )

    first = await env.repository.get("ner_opa_cohort_000", scope())
    await review_modelling(
        env.service,
        "ner_opa_cohort_000",
        scope(),
        expected_revision=first.revision,
        draft_item_id=first.current_draft.item_id,
        draft_revision=first.current_draft.revision,
        decision="reviewed",
    )
    assert (
        await env.db.thread_items.count_documents(
            {
                "thread_id": "ner_opa_cohort_000",
                "type": "model_review",
            }
        )
        == 1
    )
    assert (
        await env.db.thread_items.count_documents(
            {
                "thread_id": "ner_opa_cohort_001",
                "type": "model_review",
            }
        )
        == 0
    )
    second = await env.repository.get("ner_opa_cohort_001", scope())
    await review_modelling(
        env.service,
        "ner_opa_cohort_001",
        scope(),
        expected_revision=second.revision,
        draft_item_id=second.current_draft.item_id,
        draft_revision=second.current_draft.revision,
        decision="reviewed",
    )
    assert (
        await env.db.thread_items.count_documents(
            {
                "thread_id": "ner_opa_cohort_001",
                "type": "model_review",
            }
        )
        == 1
    )
    replay = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert replay.status_code == 202
    assert replay.json()["finished"] == 2
    assert len(state["calls"]) == 2
    assert env.model_calls == ["source1", "source2"] * 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_material_alias_can_be_primary_for_one_child(batch_env):
    env = batch_env
    env.model_material[0] = True
    body = {**request("model_material"), "task": "datamodel"}
    preview = await env.client.post(
        "/api/thread-batches/preview",
        json={key: value for key, value in body.items() if key != "batch_id"},
    )
    assert preview.status_code == 200, preview.text
    items = preview.json()["items"]
    assert [item["preview"]["materials"][0]["role"] for item in items] == [
        "reference",
        "primary",
    ]
    assert [len(item["preview"]["reference_materials"]) for item in items] == [1, 0]
    started = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert started.status_code == 202, started.text
    assert env.frozen_calls == [("source1", "source2")]
    for position in range(2):
        child = await env.repository.get(f"model_material_{position:03d}", scope())
        assert len(child.documents) == 1
        assert (await env.repository.prepared_for(child)).prompt_sha256 == items[
            position
        ]["preview"]["prompt"]["sha256"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_cohort_stale_preview_rejects_all_children(batch_env):
    env = batch_env
    body = {**request("model_stale"), "task": "datamodel"}
    preview = await env.client.post(
        "/api/thread-batches/preview",
        json={key: value for key, value in body.items() if key != "batch_id"},
    )
    assert preview.status_code == 200, preview.text
    env.model_suffix[0] = " changed"
    rejected = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert rejected.status_code == 409, rejected.text
    assert await env.db.thread_batches.find_one({"_id": "model_stale"}) is None
    assert (
        await env.repository.threads.count_documents(
            {"_id": {"$regex": "^model_stale_"}}
        )
        == 0
    )
    assert env.frozen_calls == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_datamodel_cohort_fresh_access_failure_aborts_atomic_publication(
    batch_env,
):
    env = batch_env
    body = {**request("model_denied"), "task": "datamodel"}
    preview = await env.client.post(
        "/api/thread-batches/preview",
        json={key: value for key, value in body.items() if key != "batch_id"},
    )
    assert preview.status_code == 200
    env.frozen_denied[0] = True
    response = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert response.status_code == 403
    assert env.frozen_calls == [("source1", "source2")]
    assert await env.db.thread_batches.find_one({"_id": "model_denied"}) is None
    assert (
        await env.repository.threads.count_documents(
            {"_id": {"$regex": "^model_denied_"}}
        )
        == 0
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_paused_stage_gate_does_not_count_as_finished_child(batch_env):
    env = batch_env
    body = {**request("model_gate"), "task": "datamodel"}
    preview = await env.client.post(
        "/api/thread-batches/preview",
        json={key: value for key, value in body.items() if key != "batch_id"},
    )
    started = await env.client.post(
        "/api/thread-batches",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert started.status_code == 202
    gate = {
        "attempt_id": "attempt",
        "stage_id": "questions",
        "checkpoint_item_id": "checkpoint",
        "checkpoint_sha256": "a" * 64,
    }
    await env.repository.threads.update_one(
        {"_id": "model_gate_000"},
        {
            "$set": {"status": "needs_review", "pending_stage_review": gate},
        },
    )
    paused = (await env.client.get("/api/thread-batches/model_gate")).json()
    assert paused["finished"] == 0
    assert paused["items"][0]["pending_stage_review"] == gate
    await env.repository.threads.update_one(
        {"_id": "model_gate_000"},
        {
            "$set": {
                "pending_stage_review": None,
                "current_draft": {"item_id": "draft"},
            },
        },
    )
    terminal = (await env.client.get("/api/thread-batches/model_gate")).json()
    assert terminal["finished"] == 1
    assert terminal["items"][0]["draft_item_id"] == "draft"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_configured_batch_limit_rejects_all_tasks_before_child_preparation(
    batch_env,
):
    env = batch_env
    assert WorkflowConfig().max_batch_documents == 20
    assert WorkflowConfig(max_batch_documents=200).max_batch_documents == 200
    with pytest.raises(ValueError):
        WorkflowConfig(max_batch_documents=201)
    documents = [f"source{index}" for index in range(21)]
    for task in ("annotation", "datamodel", "extraction"):
        body = {**request(f"oversize_{task}", documents), "task": task}
        if task == "datamodel":
            body["expected_prepared_sha256"] = "a" * 64
        if task == "extraction":
            body.update(
                {
                    "model_draft": env.draft.model_dump(mode="json"),
                    "candidate_sha256": env.candidate.candidate_sha256,
                }
            )
        response = await env.client.post("/api/thread-batches", json=body)
        assert response.status_code == 422, (task, response.text)
        assert response.json()["detail"]["code"] == "thread.batch.documents_count"
        assert await env.db.thread_batches.find_one({"_id": body["batch_id"]}) is None
    assert env.prepared_calls == env.model_calls == env.extraction_calls == []
