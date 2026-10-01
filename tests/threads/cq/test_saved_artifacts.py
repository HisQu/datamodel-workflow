"""Consolidate verified question producers without resuming or approving them."""

from __future__ import annotations

import json

import pytest
import yaml
from datamodel_workflow.threads.saved_artifacts import SavedArtifactContext

from rdflib import Graph
from rdflib.namespace import DCTERMS, PROV

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.generation.saved_artifacts import SavedArtifactSelector
from datamodel_workflow.provenance import identity_iri
from datamodel_workflow.threads.cq.decisions import load_cq_decision_item
from datamodel_workflow.threads.event_provenance import _cq_event_input
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.saved_artifacts import resolve_saved_artifact
from tests.support.modelling import (
    cq_first_recipe,
    cq_response,
    model_response,
    plan_response,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    saved_model_draft,
    start_model_thread,
)

from tests.support.threads import hydrated_item_document

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _run_body(thread_id, revision, **extra):
    return {
        "expected_revision": revision,
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        **extra,
    }


def _decision_body(revision, selector, question, *, operation="consolidate"):
    return {
        "operation_id": operation,
        "expected_revision": revision,
        "source_selections": [
            {
                "source": {"kind": "saved_artifact", "selector": selector},
                "source_question_ids": [question["id"]],
            }
        ],
        "action": "keep",
        "results": [question],
        "reason": "Retain this proposed question.",
    }


@pytest.mark.parametrize("kind", ["cqs", "plan"])
async def test_paused_question_stage_consolidates_then_seeds_next_attempt(
    model_http, kind
):
    client, service, database, state = model_http
    thread_id = f"cq-paused-{kind}"
    thread = await start_model_thread(client, thread_id)
    recipe = cq_first_recipe()
    stage = recipe["stages"][0 if kind == "cqs" else 1]
    stage.pop("inputs", None)
    if kind == "plan":
        stage["messages"][-1]["template"] = stage["messages"][-1]["template"].split(
            "\nPreserve these questions:",
        )[0]
    stage["review_after"] = True
    recipe["stages"] = [stage]
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    response = cq_response() if kind == "cqs" else plan_response()
    state["fixtures"].append([completion_response(response)])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=_run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    paused = (await client.get(f"/api/threads/{thread_id}")).json()
    assert paused["status"] == "needs_review" and paused["current_draft"] is None
    gate = paused["pending_stage_review"]
    checkpoint = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": gate["checkpoint_item_id"],
        }
    )
    proposal = (await hydrated_item_document(service.repository, checkpoint))["body"][
        "stage"
    ]["proposal"]
    menu = await client.get(
        f"/api/threads/{thread_id}/saved-artifacts", params={"kind": kind}
    )
    assert menu.status_code == 200, menu.text
    selector = menu.json()["items"][0]["selector"]
    assert selector == {
        "thread_id": thread_id,
        "item_id": gate["checkpoint_item_id"],
        "stage_id": gate["stage_id"],
        "sha256": json_sha256(proposal),
    }
    saved = await client.post(
        f"/api/threads/{thread_id}/cq-decisions",
        json=_decision_body(
            paused["revision"],
            selector,
            proposal["questions"][0],
        ),
    )
    assert saved.status_code == 200, saved.text
    current = saved.json()
    assert current["status"] == "needs_review"
    assert current["pending_stage_review"] == gate
    assert current["current_attempt_id"] == paused["current_attempt_id"]
    assert len(state["calls"]) == 1 and len(state["calls"][0]) == 1
    recorded = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": "consolidate"}
    )
    source = recorded["body"]["sources"][0]
    assert source["collection"] == {
        "questions": proposal["questions"],
        "unresolved": proposal.get("unresolved", []),
    }
    assert source["origin"]["item_id"] == gate["checkpoint_item_id"]
    assert source["origin"]["attempt_id"] == paused["current_attempt_id"]
    assert source["origin"]["sha256"] == selector["sha256"]
    assert recorded["body"]["result"]["questions"] == proposal["questions"]
    assert not any(
        name in json.dumps(recorded["body"])
        for name in (
            "rendered_messages",
            "expected_answer",
            "release_authorized",
        )
    )
    assert (
        await database.thread_items.find_one({"_id": checkpoint["_id"]}) == checkpoint
    )
    closed = await client.post(
        f"/api/threads/{thread_id}/stage-review",
        json={
            "expected_revision": current["revision"],
            "operation_id": "close-old-attempt",
            **gate,
            "decision": "changes_requested",
            "reason": "Use the consolidated questions in a new attempt.",
        },
    )
    assert closed.status_code == 200, closed.text
    next_recipe = cq_first_recipe()
    next_recipe["stages"] = next_recipe["stages"][1:]
    next_recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(next_recipe, sort_keys=False)
    body = _run_body(
        thread_id, closed.json()["revision"], cq_decision_item_id="consolidate"
    )
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    next_plan = json.loads(plan_response())
    next_plan["questions"] = proposal["questions"]
    state["fixtures"].append(
        [
            completion_response(json.dumps(next_plan)),
            completion_response(model_response()),
        ]
    )
    next_run = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert next_run.status_code == 202, next_run.text
    await run_model_worker(service, state)
    finished = (await client.get(f"/api/threads/{thread_id}")).json()
    assert (
        finished["status"] == "needs_review" and finished["current_draft"] is not None
    )
    assert finished["current_attempt_id"] != paused["current_attempt_id"]
    assert len(state["calls"][1]) == 2
    attempt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": finished["current_attempt_id"],
        }
    )
    assert (
        await service.repository.prepared_for(
            await service.repository.get(
                attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
            ),
            attempt["item_id"],
        )
    ).inputs.reuse.selected_cqs.proposal.model_dump(mode="json") == recorded["body"][
        "result"
    ]
    assert (
        await database.thread_items.find_one({"_id": checkpoint["_id"]}) == checkpoint
    )


async def test_saved_draft_cq_source_checks_private_identity_hash_and_live_lineage(
    model_http,
):
    client, service, database, state = model_http
    _, source = await saved_model_draft(client, service, state, "cq-producer")
    created = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "cq-consumer",
            "task": "datamodel",
            "branch": "proposal",
            "document_ids": ["s1"],
            "intent": "Model the first document using the reviewed questions.",
        },
    )
    assert created.status_code == 201, created.text
    target = created.json()
    menu = await client.get(
        "/api/threads/cq-producer/saved-artifacts", params={"kind": "plan"}
    )
    selector = menu.json()["items"][0]["selector"]
    draft = await database.thread_items.find_one(
        {"thread_id": "cq-producer", "item_id": source["item_id"]}
    )
    plan = next(
        stage["proposal"]
        for stage in (await hydrated_item_document(service.repository, draft))["body"][
            "content"
        ]["stages"]
        if stage["proposal_kind"] == "plan"
    )
    question = plan["questions"][0]
    body = _decision_body(target["revision"], selector, question)
    foreign = await client.post(
        "/api/threads/cq-consumer/cq-decisions",
        json=body,
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    wrong_hash = await client.post(
        "/api/threads/cq-consumer/cq-decisions",
        json={
            **body,
            "source_selections": [
                {
                    "source": {
                        "kind": "saved_artifact",
                        "selector": {
                            **selector,
                            "sha256": "0" * 64,
                        },
                    },
                    "source_question_ids": ["q1"],
                }
            ],
        },
    )
    assert wrong_hash.status_code == 422
    assert wrong_hash.json()["detail"]["code"] == "thread.saved_artifact.hash_mismatch"
    attempt = await database.thread_items.find_one(
        {
            "thread_id": "cq-producer",
            "item_id": draft["body"]["attempt_id"],
        }
    )
    document = (
        (
            await service.repository.prepared_for(
                await service.repository.get(
                    attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
                ),
                attempt["item_id"],
            )
        )
        .inputs.evidence.sources[0]
        .document
    )
    state["excluded_sources"] = {document}
    revoked = await client.post("/api/threads/cq-consumer/cq-decisions", json=body)
    assert revoked.status_code == 403
    assert (
        await database.thread_items.count_documents(
            {"thread_id": "cq-consumer", "type": "cq_decision"}
        )
        == 0
    )
    state["excluded_sources"] = set()
    saved = await client.post("/api/threads/cq-consumer/cq-decisions", json=body)
    assert saved.status_code == 200, saved.text
    scope = ThreadScope(project_id="rg", owner_id="alice")

    async def check(_repository, _scope, references):
        if any(reference in state["excluded_sources"] for reference in references):
            raise CorpusReadAccessDenied("source excluded")

    loaded = await load_cq_decision_item(
        service,
        "cq-consumer",
        scope,
        "consolidate",
        branch="proposal",
        check_frozen_sources=check,
    )
    assert loaded.item.body.sources[0].origin.thread_id == "cq-producer"
    assert loaded.item.body.sources[0].origin.draft_revision == 1
    graph = Graph().parse(data=_cq_event_input(loaded, scope).content, format="nt")
    producer_origin = loaded.item.body.sources[0].origin.model_dump(mode="json")
    artifact_entity = identity_iri("rg", "entity:saved-artifact", producer_origin)
    producer_record = identity_iri(
        "rg", "entity:saved-record", ("cq-producer", source["item_id"], 1)
    )
    producer_attempt = identity_iri(
        "rg", "activity:attempt", ("cq-producer", draft["body"]["attempt_id"])
    )
    assert (artifact_entity, PROV.wasDerivedFrom, producer_record) in graph
    assert (producer_record, DCTERMS.isPartOf, producer_attempt) in graph
    recipe = cq_first_recipe()
    recipe["stages"] = recipe["stages"][1:]
    recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    preview = await client.post(
        "/api/threads/cq-consumer/model-preview",
        json={
            **_run_body(
                "cq-consumer",
                saved.json()["revision"],
                cq_decision_item_id="consolidate",
            ),
            "document_ids": ["s1"],
        },
    )
    assert preview.status_code == 200, preview.text
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
        ),
        attempt["item_id"],
    )
    with pytest.raises(InvalidRequest) as rejection:
        await resolve_saved_artifact(
            service.repository,
            scope,
            SavedArtifactContext(
                branch="proposal",
                snapshot_sha256=prepared.inputs.scope.snapshot.closure_sha256,
                primary_sources=(prepared.inputs.evidence.sources[0].document,),
            ),
            selector=SavedArtifactSelector.model_validate(selector),
            kind="plan",
            alias="seed",
            check_frozen_sources=check,
        )
    assert rejection.value.code == "thread.saved_artifact.source_mismatch"
    with pytest.raises(ResourceNotFound):
        await load_cq_decision_item(
            service,
            "cq-consumer",
            ThreadScope(project_id="other", owner_id="alice"),
            "consolidate",
            branch="proposal",
            check_frozen_sources=check,
        )
    state["excluded_sources"] = {document}
    with pytest.raises(CorpusReadAccessDenied):
        await load_cq_decision_item(
            service,
            "cq-consumer",
            scope,
            "consolidate",
            branch="proposal",
            check_frozen_sources=check,
        )
    state["excluded_sources"] = set()
    await database.thread_items.update_one(
        {"thread_id": "cq-consumer", "item_id": "consolidate"},
        {"$set": {"body.sources.0.origin.attempt_id": "another-attempt"}},
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await load_cq_decision_item(
            service,
            "cq-consumer",
            scope,
            "consolidate",
            branch="proposal",
            check_frozen_sources=check,
        )
    assert rejection.value.code == "integrity_violation"
