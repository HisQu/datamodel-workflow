"""Complete private annotation stages feed new workflows with original identities."""

import json

import pytest
import yaml

from datamodel_workflow.content_hash import json_sha256
from datamodel_workflow.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.generation.context import ValidationReport
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)
from datamodel_workflow.generation.saved_artifacts import AnnotationCollection
from datamodel_workflow.threads.modelling_drafts import reusable_stage_proposal
from datamodel_workflow.generation.modelling_output import DurableStage
from tests.support.modelling import (
    artifact_stage,
    model_response,
    plan_response,
    source_document,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)

from datamodel_workflow.threads.models import ThreadScope
from tests.support.threads import hydrated_item_document

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _donor_recipe(paused):
    annotation = yaml.safe_load(bundled_annotation_prompt())["stages"][0]
    for message in annotation["messages"]:
        message["template"] = message["template"].replace("{examples}", "")
    annotation["review_after"] = paused
    recipe = yaml.safe_load(bundled_modelling_prompt())
    plan = recipe["stages"][0]
    plan["inputs"] = {"annotations": annotation["id"]}
    plan["messages"][-1]["template"] += "\nAnnotations: {input.annotations}"
    recipe["stages"].insert(0, annotation)
    return yaml.safe_dump(recipe)


def _recipient_recipe(consumer):
    recipe = yaml.safe_load(bundled_modelling_prompt())
    if consumer == "assessment":
        stage = artifact_stage("ai_review")
        recipe["stages"] = [stage]
    else:
        stage = recipe["stages"][0]
    stage["inputs"] = {"annotations": "external.saved_annotations"}
    stage["messages"][-1]["template"] += "\nAnnotations: {input.annotations}"
    recipe["external_inputs"] = {"saved_annotations": "annotations"}
    return yaml.safe_dump(recipe)


def _body(thread, thread_id, selector=None):
    return {
        "expected_revision": thread["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        **({"artifact_inputs": {"saved_annotations": selector}} if selector else {}),
    }


async def _saved_annotations(model_http, paused):
    client, service, database, state = model_http
    state["annotation_labels"] = ("Person",)
    state["prompt_yaml"] = _donor_recipe(paused)
    state["pause_return_delay"] = 0.05
    thread = await start_model_thread(client, "annotations-origin")
    replies = [
        completion_response(f'Header:\nEntities: [Person: "{name}"]\nSubentries:\n')
        for name in ("Alice", "Bob")
    ]
    if not paused:
        replies.extend(
            [
                completion_response(plan_response()),
                completion_response(model_response()),
            ]
        )
    state["fixtures"].append(replies)
    queued = await client.post(
        "/api/threads/annotations-origin/model",
        json=_body(thread, "annotations-origin"),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    menu = await client.get(
        "/api/threads/annotations-origin/saved-artifacts",
        params={"kind": "annotations"},
    )
    assert menu.status_code == 200, menu.text
    (candidate,) = menu.json()["items"]
    assert candidate["source_type"] == ("stage_checkpoint" if paused else "draft")
    origin = (await client.get("/api/threads/annotations-origin")).json()
    item = await database.thread_items.find_one(
        {"thread_id": "annotations-origin", "item_id": candidate["selector"]["item_id"]}
    )
    attempt_id = origin["current_attempt_id"]
    attempt = await database.thread_items.find_one(
        {"thread_id": "annotations-origin", "item_id": attempt_id}
    )
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
        ),
        attempt["item_id"],
    )
    if paused:
        assert item["body"]["ordinal"] == 1
        rows = (
            await database.thread_items.find(
                {"thread_id": "annotations-origin", "type": "stage_checkpoint"}
            )
            .sort("sequence", 1)
            .to_list()
        )
        hydrated_stages = []
        for row in rows:
            leaf = await service.repository.decode_item(row)
            assert leaf.type == "stage_checkpoint"
            hydrated_stages.append(leaf.body.stage)
        stages = tuple(hydrated_stages)
    else:
        stages = tuple(
            DurableStage.model_validate_json(json.dumps(stage))
            for stage in (await hydrated_item_document(service.repository, item))[
                "body"
            ]["content"]["stages"]
        )
    _, collection = reusable_stage_proposal(
        prepared, stages, "annotate", expected_kinds={"annotation"}
    )
    assert isinstance(collection, AnnotationCollection)
    payload = collection.model_dump(mode="json")
    assert [row["source_id"] for row in payload] == ["s1", "s2"]
    assert candidate["selector"]["sha256"] == json_sha256(payload)
    return origin, candidate["selector"], prepared, stages, payload


@pytest.mark.parametrize("paused", [False, True], ids=["draft", "checkpoint"])
@pytest.mark.parametrize("consumer", ["model", "assessment"])
async def test_saved_collection_preview_and_execution_keep_bytes_and_origin(
    model_http, paused, consumer
):
    client, service, database, state = model_http
    origin, selector, _, _, payload = await _saved_annotations(model_http, paused)
    before = await database.threads.find_one({"_id": "annotations-origin"})
    state.pop("annotation_labels")
    state["prompt_yaml"] = _recipient_recipe(consumer)
    recipient = await start_model_thread(client, "annotations-recipient")
    body = _body(recipient, "annotations-recipient", selector)
    preview = await client.post(
        "/api/threads/annotations-recipient/model-preview", json=body
    )
    assert preview.status_code == 200, preview.text
    messages = preview.json()["stages"][0]["messages"]
    marker = "Annotations: "
    rendered = next(
        message["content"].split(marker)[-1].strip()
        for message in messages
        if marker in message["content"]
    )
    assert json.loads(rendered) == payload
    queued = await client.post(
        "/api/threads/annotations-recipient/model",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    current = await database.threads.find_one({"_id": "annotations-recipient"})
    frozen = await service.repository.prepared_for(
        await service.repository.get(
            current["_id"], ThreadScope(project_id="rg", owner_id="alice")
        ),
    )
    (selected,) = frozen.inputs.reuse.selected_artifacts
    assert selected.proposal.model_dump(mode="json") == payload
    assert selected.origin.thread_id == "annotations-origin"
    assert selected.origin.attempt_id == origin["current_attempt_id"]
    assert selected.origin.item_id == selector["item_id"]
    assert selected.origin.stage_id == "annotate"
    assert selected.origin.sha256 == json_sha256(payload)
    state["fixtures"].append(
        [
            completion_response(
                json.dumps(
                    {
                        "summary": "Reviewed annotations",
                        "findings": [
                            {
                                "severity": "info",
                                "observation": "The first annotation names Alice.",
                                "rationale": "The exact saved collection contains this source value.",
                                "citations": [
                                    {
                                        "input": "artifact",
                                        "pointer": "/0/annotation/header/0/value",
                                        "quote": "Alice",
                                    }
                                ],
                            }
                        ],
                    }
                )
            )
        ]
        if consumer == "assessment"
        else [
            completion_response(plan_response()),
            completion_response(model_response()),
        ]
    )
    await run_model_worker(service, state)
    calls = state["calls"][-1]
    assert len(calls) == (1 if consumer == "assessment" else 2)
    assert [
        {"role": message.role, "content": message.content}
        for message in calls[0].messages
    ] == messages
    recipient = (await client.get("/api/threads/annotations-recipient")).json()
    assert recipient["status"] == "needs_review"
    result = await database.thread_items.find_one(
        {"thread_id": "annotations-recipient", "type": "draft"}
    )
    assert (await hydrated_item_document(service.repository, result))["body"][
        "content"
    ]["report"]["valid"] is True
    if consumer == "assessment":
        target = (await hydrated_item_document(service.repository, result))["body"][
            "content"
        ]["stages"][0]["proposal"]["target"]
        assert target["kind"] == "annotations"
        assert target["producer_id"] == "annotate"
        assert target["origin"] == selected.origin.model_dump(mode="json")
    assert await database.threads.find_one({"_id": "annotations-origin"}) == before
    assert await database.accepted_results.count_documents({}) == 0


async def test_partial_invalid_and_reordered_collections_are_unavailable(model_http):
    client, _, database, _ = model_http
    _, selector, prepared, stages, _ = await _saved_annotations(model_http, True)
    for altered, code in (
        (stages[:1], "thread.saved_artifact.annotation_incomplete"),
        (tuple(reversed(stages)), "thread.saved_artifact.annotation_incomplete"),
        (
            (
                stages[0].model_copy(update={"report": ValidationReport(valid=False)}),
                stages[1],
            ),
            "thread.saved_artifact.stage_invalid",
        ),
    ):
        with pytest.raises(InvalidRequest) as rejection:
            reusable_stage_proposal(
                prepared, altered, "annotate", expected_kinds={"annotation"}
            )
        assert rejection.value.code == code
    with pytest.raises(IntegrityViolation) as rejection:
        reusable_stage_proposal(
            prepared,
            (stages[0].model_copy(update={"proposal_kind": "plan"}), stages[1]),
            "annotate",
            expected_kinds={"annotation"},
        )
    assert rejection.value.code == "integrity_violation"
    first = await database.thread_items.find_one(
        {
            "thread_id": "annotations-origin",
            "type": "stage_checkpoint",
            "body.ordinal": 0,
        }
    )
    menu = await client.get(
        "/api/threads/annotations-origin/saved-artifacts",
        params={"kind": "annotations", "limit": 1},
    )
    assert menu.status_code == 200, menu.text
    assert menu.json()["items"] == []
    assert first["item_id"] != selector["item_id"]


async def test_private_collection_checks_hash_exact_sources_and_current_grant(
    model_http,
):
    client, _, database, state = model_http
    _, selector, prepared, _, _ = await _saved_annotations(model_http, True)
    state.pop("annotation_labels")
    state["prompt_yaml"] = _recipient_recipe("model")
    recipient = await start_model_thread(client, "annotations-recipient")
    body = _body(recipient, "annotations-recipient", selector)
    positive = await client.post(
        "/api/threads/annotations-recipient/model-preview", json=body
    )
    assert positive.status_code == 200, positive.text
    attempts_before = await database.thread_items.count_documents(
        {"thread_id": "annotations-recipient", "type": "attempt"}
    )
    first_checkpoint = await database.thread_items.find_one(
        {
            "thread_id": "annotations-origin",
            "type": "stage_checkpoint",
            "body.ordinal": 0,
        }
    )
    for faulty, code in (
        (
            {
                **body,
                "artifact_inputs": {
                    "saved_annotations": {**selector, "sha256": "0" * 64}
                },
            },
            "thread.saved_artifact.hash_mismatch",
        ),
        (
            {
                **body,
                "artifact_inputs": {
                    "saved_annotations": {
                        **selector,
                        "item_id": first_checkpoint["item_id"],
                    }
                },
            },
            "thread.saved_artifact.annotation_incomplete",
        ),
        (
            {**body, "document_ids": ["s2", "s1"]},
            "thread.saved_artifact.source_mismatch",
        ),
        ({**body, "document_ids": ["s1"]}, "thread.saved_artifact.source_mismatch"),
    ):
        rejected = await client.post(
            "/api/threads/annotations-recipient/model-preview", json=faulty
        )
        assert rejected.status_code == 422, rejected.text
        assert rejected.json()["detail"]["code"] == code
    original = state["sources"]["s1"]
    revision = original.document.model_copy(update={"revision": "v2"})
    revised = original.model_copy(
        update={
            "document": revision,
            "segments": tuple(
                segment.model_copy(update={"document": revision})
                for segment in original.segments
            ),
        }
    )
    for changed_source in (
        source_document("s1", "Alice changed the petition."),
        revised,
    ):
        state["sources"]["s1"] = changed_source
        changed = await client.post(
            "/api/threads/annotations-recipient/model-preview", json=body
        )
        assert changed.status_code == 422, changed.text
        assert (
            changed.json()["detail"]["code"] == "thread.saved_artifact.source_mismatch"
        )
    state["sources"]["s1"] = original
    foreign = await client.get(
        "/api/threads/annotations-origin/saved-artifacts",
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    state["excluded_sources"] = {prepared.inputs.evidence.sources[0].document}
    revoked = await client.post("/api/threads/annotations-recipient/model", json=body)
    assert revoked.status_code == 403, revoked.text
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "annotations-recipient", "type": "attempt"}
        )
        == attempts_before
    )
    assert len(state["calls"]) == 1
