"""Saved stage inputs cross real thread preparation, execution, and review."""

from __future__ import annotations

import json

import pytest
import yaml

from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    discovered_sources,
    selected_proposals,
)
from datamodel_workflow.generation.modelling_inputs import evidence_sources
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from datamodel_workflow.threads.modelling_drafts import load_saved_modelling_draft
from datamodel_workflow.threads.models import ModellingDraftRef
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import prepared_evidence_documents
from datamodel_workflow.threads.run_preview import prepared_input_sha256
from tests.support.modelling import (
    artifact_recipe,
    artifact_response,
    model_response,
    source_document,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    saved_model_draft,
    saved_search_model_draft,
    start_model_thread,
)

from tests.support.threads import hydrated_item_document

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

SELECTION = {"provider": "test", "model": "test"}


async def _candidate(client, thread_id: str, kind: str) -> dict:
    response = await client.get(
        f"/api/threads/{thread_id}/saved-artifacts", params={"kind": kind}
    )
    assert response.status_code == 200, response.text
    candidates = [item for item in response.json()["items"] if item["kind"] == kind]
    assert len(candidates) == 1, candidates
    return candidates[0]


def _body(thread: dict, thread_id: str, selections: dict[str, dict]) -> dict:
    return {
        "expected_revision": thread["revision"],
        "selection": SELECTION,
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        "artifact_inputs": {
            alias: candidate["selector"] for alias, candidate in selections.items()
        },
    }


async def test_saved_plan_model_can_be_edited_reviewed_and_used_for_draft_extraction(
    model_http,
) -> None:
    client, service, database, state = model_http
    source_thread, source = await saved_model_draft(
        client, service, state, "plan-source"
    )
    source_attempt = await database.thread_items.find_one(
        {
            "thread_id": "plan-source",
            "item_id": source_thread["current_attempt_id"],
        }
    )
    source_draft = await database.thread_items.find_one(
        {
            "thread_id": "plan-source",
            "item_id": source["item_id"],
        }
    )
    plan = await _candidate(client, "plan-source", "plan")
    assert plan["selector"]["item_id"] == source["item_id"]
    assert plan["selector"]["stage_id"] == source["stage_id"]

    recipe = yaml.safe_load(bundled_modelling_prompt())
    model = recipe["stages"][1]
    model["inputs"] = {"plan": "external.saved_plan"}
    recipe.update(
        schema_version=2, external_inputs={"saved_plan": "plan"}, stages=[model]
    )
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)

    thread_id = "model-from-saved-plan"
    started = await start_model_thread(client, thread_id)
    body = _body(started, thread_id, {"saved_plan": plan})
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert [item["stage_id"] for item in view["stages"]] == [model["id"]]
    assert "Who petitioned?" in str(view["stages"][0]["messages"])
    assert view["selected_artifacts"][0]["origin"]["stage_id"] == source["stage_id"]
    assert (
        view["selected_artifacts"][0]["origin"]["sha256"] == plan["selector"]["sha256"]
    )

    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    thread = await service.repository.get(
        thread_id, ThreadScope(project_id="rg", owner_id="alice")
    )
    prepared = await service.repository.prepared_for(thread)
    assert prepared_input_sha256(prepared) == view["prepared_input_sha256"]
    selected = prepared.inputs.reuse.selected_artifacts[0]
    assert (selected.alias, selected.kind, selected.origin.thread_id) == (
        "saved_plan",
        "plan",
        "plan-source",
    )
    assert selected.origin.item_id == source["item_id"]
    assert selected.origin.attempt_id == source_thread["current_attempt_id"]
    assert selected.origin.sha256 == plan["selector"]["sha256"]

    state["fixtures"].append([completion_response(model_response())])
    await run_model_worker(service, state)
    assert len(state["calls"][-1]) == 1
    assert "Who petitioned?" in str(state["calls"][-1][0].messages)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_review"
    original = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": current["current_draft"]["item_id"],
        }
    )
    original_attempt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": current["current_attempt_id"],
        }
    )
    content = (await hydrated_item_document(service.repository, original))["body"][
        "content"
    ]
    assert content["selected_plan_stage_id"] == "external.saved_plan"
    selected_output = selected_proposals(
        prepared, ModellingOutput.model_validate_json(json.dumps(content))
    )
    assert selected_output.plan == selected.proposal
    assert selected_output.model is not None
    calls_before_review = len(state["calls"])

    provenance = await client.get(
        f"/api/threads/{thread_id}/drafts/{current['current_draft']['item_id']}/provenance",
        params={"revision": 1},
    )
    assert provenance.status_code == 200, provenance.text
    assert plan["selector"]["sha256"] in provenance.text

    proposed = selected_output.model
    corrected_tbox = proposed.tbox + (
        "\n<https://example.org/own#Petition> "
        '<http://www.w3.org/2000/01/rdf-schema#comment> "saved plan correction" .\n'
    )
    edited = await client.put(
        f"/api/threads/{thread_id}/model-draft",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": current["current_draft"]["item_id"],
            "draft_revision": 1,
            "tbox": corrected_tbox,
            "abox": proposed.abox,
            "shapes": proposed.shapes,
        },
    )
    assert edited.status_code == 200, edited.text
    revised = edited.json()
    assert revised["status"] == "needs_review"
    assert revised["current_draft"]["revision"] == 2
    assert len(state["calls"][-1]) == 1

    review = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": revised["revision"],
            "draft_item_id": revised["current_draft"]["item_id"],
            "draft_revision": 2,
            "decision": "reviewed",
        },
    )
    assert review.status_code == 200, review.text
    assert review.json()["status"] == "accepted"
    candidate = await client.get(
        "/api/threads/extraction-candidate",
        params={
            "model_thread_id": thread_id,
            "draft_item_id": revised["current_draft"]["item_id"],
            "draft_revision": 2,
        },
    )
    assert candidate.status_code == 200, candidate.text
    assert candidate.json()["authority"] == "draft"
    assert candidate.json()["release_authorized"] is False
    revised_provenance = await client.get(
        f"/api/threads/{thread_id}/drafts/{revised['current_draft']['item_id']}/provenance",
        params={"revision": 2},
    )
    assert revised_provenance.status_code == 200, revised_provenance.text
    assert plan["selector"]["sha256"] in revised_provenance.text
    assert len(state["calls"]) == calls_before_review
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": "plan-source",
                "item_id": source["item_id"],
            }
        )
        == source_draft
    )
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": "plan-source",
                "item_id": source_thread["current_attempt_id"],
            }
        )
        == source_attempt
    )
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": thread_id,
                "item_id": original["item_id"],
            }
        )
        == original
    )
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": thread_id,
                "item_id": current["current_attempt_id"],
            }
        )
        == original_attempt
    )


async def test_discovered_evidence_survives_two_saved_artifact_reuses_and_current_denial(
    model_http,
) -> None:
    client, service, database, state = model_http
    source, _source_ref, discovered = await saved_search_model_draft(
        client,
        service,
        database,
        state,
        "search-origin",
        search_stage="model",
    )
    original_attempt = await database.thread_items.find_one(
        {
            "thread_id": "search-origin",
            "item_id": source["current_attempt_id"],
        }
    )
    original_prepared = await service.repository.prepared_for(
        await service.repository.get(
            original_attempt["thread_id"],
            ThreadScope(project_id="rg", owner_id="alice"),
        ),
        original_attempt["item_id"],
    )
    original_draft = await database.thread_items.find_one(
        {
            "thread_id": "search-origin",
            "item_id": source["current_draft"]["item_id"],
        }
    )
    original_output = ModellingOutput.model_validate_json(
        json.dumps(
            (await hydrated_item_document(service.repository, original_draft))["body"][
                "content"
            ]
        )
    )
    assert discovered_sources(original_prepared, original_output.stages[:1]) == ()
    assert discovered_sources(original_prepared, original_output.stages) == (
        discovered,
    )
    state["modelling_input_overrides"] = {
        "target": original_prepared.inputs.target,
        "scope": original_prepared.inputs.scope,
    }
    origin_model = await _candidate(client, "search-origin", "model")
    recipe = yaml.safe_load(artifact_recipe("tbox"))
    tbox = recipe["stages"][0]
    tbox["inputs"] = {"prior_model": "external.previous_model"}
    tbox["messages"][-1]["template"] += "\nPrevious model: {input.prior_model}"
    recipe["external_inputs"] = {"previous_model": "model"}
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    intermediate = await start_model_thread(client, "inherited-tbox")
    body = _body(intermediate, "inherited-tbox", {"previous_model": origin_model})
    preview = await client.post("/api/threads/inherited-tbox/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    queued = await client.post(
        "/api/threads/inherited-tbox/model",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    state["fixtures"].append([completion_response(artifact_response("tbox"))])
    await run_model_worker(service, state)
    assert len(state["calls"][-1]) == 1
    inherited_tbox = await _candidate(client, "inherited-tbox", "tbox")
    inherited_attempt = await database.thread_items.find_one(
        {
            "thread_id": "inherited-tbox",
            "type": "attempt",
        }
    )
    inherited_prepared = await service.repository.prepared_for(
        await service.repository.get(
            inherited_attempt["thread_id"],
            ThreadScope(project_id="rg", owner_id="alice"),
        ),
        inherited_attempt["item_id"],
    )
    assert discovered.document in prepared_evidence_documents(inherited_prepared)
    assert (
        inherited_prepared.inputs.reuse.selected_artifacts[0].origin.thread_id
        == "search-origin"
    )
    assert inherited_prepared.inputs.evidence.corpus_search_policy is None
    inherited_current = (await client.get("/api/threads/inherited-tbox")).json()
    with pytest.raises(CorpusReadAccessDenied):
        await load_saved_modelling_draft(
            service.repository,
            ThreadScope(project_id="rg", owner_id="alice"),
            ModellingDraftRef(
                model_thread_id="inherited-tbox",
                draft_item_id=inherited_current["current_draft"]["item_id"],
                draft_revision=1,
            ),
            "proposal",
        )

    recipe = yaml.safe_load(artifact_recipe("abox"))
    abox = recipe["stages"][0]
    abox["inputs"] = {"tbox": "external.reused_tbox"}
    abox["messages"][-1]["template"] += "\nSaved ontology: {input.tbox}"
    recipe["external_inputs"] = {"reused_tbox": "tbox"}
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    target = await start_model_thread(client, "second-reuse")
    second_body = _body(target, "second-reuse", {"reused_tbox": inherited_tbox})
    allowed = await client.post(
        "/api/threads/second-reuse/model-preview", json=second_body
    )
    assert allowed.status_code == 200, allowed.text
    selected = allowed.json()["selected_artifacts"][0]
    assert selected["origin"]["thread_id"] == "inherited-tbox"
    assert selected["origin"]["sha256"] == inherited_tbox["selector"]["sha256"]

    state["excluded_sources"] = {discovered.document}
    denied_preview = await client.post(
        "/api/threads/second-reuse/model-preview", json=second_body
    )
    assert denied_preview.status_code == 403, denied_preview.text
    denied_queue = await client.post(
        "/api/threads/second-reuse/model",
        json={
            **second_body,
            "expected_prepared_sha256": allowed.json()["prepared_input_sha256"],
        },
    )
    assert denied_queue.status_code == 403, denied_queue.text
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "second-reuse",
                "type": "attempt",
            }
        )
        == 0
    )

    recipe = yaml.safe_load(artifact_recipe("tbox"))
    recipe["external_inputs"] = {"previous_model": "model"}
    recipe["stages"][0]["inputs"] = {"prior_model": "external.previous_model"}
    recipe["stages"][0]["messages"][-1]["template"] += (
        "\nPrevious model: {input.prior_model}"
    )
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    denied_model = await client.post(
        "/api/threads/second-reuse/model-preview",
        json=_body(
            target,
            "second-reuse",
            {"previous_model": origin_model},
        ),
    )
    assert denied_model.status_code == 403, denied_model.text

    earlier_plan = await _candidate(client, "search-origin", "plan")
    recipe = yaml.safe_load(bundled_modelling_prompt())
    model = recipe["stages"][1]
    model["inputs"] = {"plan": "external.earlier_plan"}
    recipe.update(
        schema_version=2, external_inputs={"earlier_plan": "plan"}, stages=[model]
    )
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    earlier_target = await start_model_thread(client, "reuse-earlier-plan")
    earlier_body = _body(
        earlier_target, "reuse-earlier-plan", {"earlier_plan": earlier_plan}
    )
    earlier_preview = await client.post(
        "/api/threads/reuse-earlier-plan/model-preview", json=earlier_body
    )
    assert earlier_preview.status_code == 200, earlier_preview.text
    queued_plan = await client.post(
        "/api/threads/reuse-earlier-plan/model",
        json={
            **earlier_body,
            "expected_prepared_sha256": earlier_preview.json()["prepared_input_sha256"],
        },
    )
    assert queued_plan.status_code == 202, queued_plan.text
    plan_attempt = await database.thread_items.find_one(
        {
            "thread_id": "reuse-earlier-plan",
            "type": "attempt",
        }
    )
    plan_prepared = await service.repository.prepared_for(
        await service.repository.get(
            plan_attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
        ),
        plan_attempt["item_id"],
    )
    assert plan_prepared.inputs.evidence.reference_materials == ()
    assert plan_prepared.inputs.reuse.selected_artifacts[0].evidence_documents == tuple(
        source.document for source in original_prepared.inputs.evidence.sources
    )
    assert discovered.document not in prepared_evidence_documents(plan_prepared)
    state["fixtures"].append([completion_response(model_response())])
    await run_model_worker(service, state)
    assert len(state["calls"][-1]) == 1
    assert (await client.get("/api/threads/reuse-earlier-plan")).json()[
        "status"
    ] == "needs_review"
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": "search-origin",
                "item_id": source["current_attempt_id"],
            }
        )
        == original_attempt
    )
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": "search-origin",
                "item_id": original_draft["item_id"],
            }
        )
        == original_draft
    )
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": "inherited-tbox",
                "item_id": inherited_attempt["item_id"],
            }
        )
        == inherited_attempt
    )


async def test_saved_model_keeps_discovered_citation_and_original_source_text(
    model_http,
) -> None:
    client, service, database, state = model_http
    source, _source_ref, discovered = await saved_search_model_draft(
        client,
        service,
        database,
        state,
        "cited-model-origin",
    )
    original_attempt = await database.thread_items.find_one(
        {
            "thread_id": "cited-model-origin",
            "item_id": source["current_attempt_id"],
        }
    )
    original_draft = await database.thread_items.find_one(
        {
            "thread_id": "cited-model-origin",
            "item_id": source["current_draft"]["item_id"],
        }
    )
    origin_prepared = await service.repository.prepared_for(
        await service.repository.get(
            original_attempt["thread_id"],
            ThreadScope(project_id="rg", owner_id="alice"),
        ),
        original_attempt["item_id"],
    )
    origin_output = ModellingOutput.model_validate_json(
        json.dumps(
            (await hydrated_item_document(service.repository, original_draft))["body"][
                "content"
            ]
        )
    )
    assert discovered_sources(origin_prepared, origin_output.stages) == (discovered,)
    saved_model = selected_proposals(origin_prepared, origin_output).model
    assert saved_model is not None
    assert any(
        citation.source_id == discovered.source_id for citation in saved_model.evidence
    )
    state["modelling_input_overrides"] = {
        "target": origin_prepared.inputs.target,
        "scope": origin_prepared.inputs.scope,
    }
    live_edited = source_document(
        discovered.source_id, "Mallory replaced the live document text."
    )
    state["sources"][discovered.source_id] = live_edited
    chosen = {
        "saved_plan": await _candidate(client, "cited-model-origin", "plan"),
        "saved_model": await _candidate(client, "cited-model-origin", "model"),
    }
    recipe = yaml.safe_load(bundled_modelling_prompt())
    model = recipe["stages"][1]
    model["inputs"] = {
        "plan": "external.saved_plan",
        "prior_model": "external.saved_model",
    }
    model["messages"][-1]["template"] += (
        "\nReuse this exact model: {input.prior_model}\nOriginal cited source: {material.inherited}"
    )
    recipe.update(
        schema_version=2,
        external_inputs={"saved_plan": "plan", "saved_model": "model"},
        materials={"inherited": discovered.document.model_dump(mode="json")},
        stages=[model],
    )
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    thread_id = "reuse-cited-model"
    started = await start_model_thread(client, thread_id)
    body = _body(started, thread_id, chosen)
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    view = preview.json()
    messages = str(view["stages"][0]["messages"])
    assert discovered.source_id in messages
    assert discovered.text in messages
    assert discovered.document.text_sha256 in messages
    assert live_edited.text not in messages
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    thread = await service.repository.get(
        thread_id, ThreadScope(project_id="rg", owner_id="alice")
    )
    prepared = await service.repository.prepared_for(thread)
    assert prepared_input_sha256(prepared) == view["prepared_input_sha256"]
    assert prepared.inputs.evidence.reference_materials == (discovered,)
    assert (
        next(
            item
            for item in evidence_sources(prepared.inputs)
            if item.source_id == discovered.source_id
        )
        == discovered
    )
    assert live_edited not in evidence_sources(prepared.inputs)

    state["fixtures"].append([completion_response(saved_model.model_dump_json())])
    await run_model_worker(service, state)
    assert len(state["calls"][-1]) == 1
    assert discovered.text in str(state["calls"][-1][0].messages)
    assert live_edited.text not in str(state["calls"][-1][0].messages)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_review"
    draft = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": current["current_draft"]["item_id"],
        }
    )
    output = ModellingOutput.model_validate_json(
        json.dumps(
            (await hydrated_item_document(service.repository, draft))["body"]["content"]
        )
    )
    assert output.report.valid is True
    assert selected_proposals(prepared, output).model == saved_model
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": "cited-model-origin",
                "item_id": original_attempt["item_id"],
            }
        )
        == original_attempt
    )
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": "cited-model-origin",
                "item_id": original_draft["item_id"],
            }
        )
        == original_draft
    )


async def test_saved_rdf_parts_run_deterministic_verification_with_original_origins(
    model_http,
) -> None:
    client, service, database, state = model_http
    chosen: dict[str, dict] = {}
    for kind in ("tbox", "abox", "shacl"):
        source_id = f"saved-{kind}"
        state["prompt_yaml"] = artifact_recipe(kind)
        started = await start_model_thread(client, source_id)
        state["fixtures"].append([completion_response(artifact_response(kind))])
        queued = await client.post(
            f"/api/threads/{source_id}/model",
            json={
                "expected_revision": started["revision"],
                "selection": SELECTION,
                "document_ids": ["s1", "s2"],
                "intent_item_id": f"{source_id}:initial",
            },
        )
        assert queued.status_code == 202, queued.text
        await run_model_worker(service, state)
        chosen[kind] = await _candidate(client, source_id, kind)

    recipe = {
        "schema_version": 2,
        "id": "verify_saved_parts",
        "external_inputs": {"ontology": "tbox", "data": "abox", "shapes": "shacl"},
        "stages": [
            {
                "id": "verify_saved",
                "parser": "verify_abox",
                "validator": "verify_abox",
                "inputs": {
                    "tbox": "external.ontology",
                    "abox": "external.data",
                    "shacl": "external.shapes",
                },
                "messages": [],
            }
        ],
    }
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    thread_id = "verify-saved-parts"
    started = await start_model_thread(client, thread_id)
    body = _body(
        started,
        thread_id,
        {
            "ontology": chosen["tbox"],
            "data": chosen["abox"],
            "shapes": chosen["shacl"],
        },
    )
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert [stage["stage_id"] for stage in view["stages"]] == ["verify_saved"]
    assert view["stages"][0]["status"] == "ready"
    assert view["stages"][0]["messages"] == []
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    thread = await service.repository.get(
        thread_id, ThreadScope(project_id="rg", owner_id="alice")
    )
    prepared = await service.repository.prepared_for(thread)
    assert prepared_input_sha256(prepared) == view["prepared_input_sha256"]

    state["fixtures"].append([])
    await run_model_worker(service, state)
    assert state["calls"][-1] == []
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_review"
    item = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": current["current_draft"]["item_id"],
        }
    )
    output = (await hydrated_item_document(service.repository, item))["body"]["content"]
    assert output["kind"] == "verification"
    assert [stage["stage_id"] for stage in output["stages"]] == ["verify_saved"]
    report = output["stages"][-1]["proposal"]
    assert report["status"] in {"passed", "failed", "unassessed"}
    for kind in ("tbox", "abox", "shacl"):
        reference = report[kind]
        source = chosen[kind]["selector"]
        assert reference["producer_id"] == source["stage_id"]
        assert reference["sha256"] == source["sha256"]
        assert reference["origin"]["thread_id"] == source["thread_id"]
        assert reference["origin"]["item_id"] == source["item_id"]
        assert reference["origin"]["stage_id"] == source["stage_id"]
        assert reference["origin"]["sha256"] == source["sha256"]
        assert not reference["producer_id"].startswith("external.")

    reviewed = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": current["current_draft"]["item_id"],
            "draft_revision": 1,
            "decision": "reviewed",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "accepted"
