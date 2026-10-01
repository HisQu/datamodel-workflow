"""A saved modelling proposal flows into a private draft extraction pilot."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
import json

import pytest
import yaml
from gta.completion import CompletionService, MockAdapter

from datamodel_workflow.extraction.engine import run_extraction
from datamodel_workflow.extraction.output import encode_extraction_result
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.run_preview import prepared_input_sha256
from datamodel_workflow.threads.worker import ThreadWorker
from tests.support.modelling import EX, cq_first_recipe, model_response, plan_response
from tests.support.modelling_actions import (
    POLICY,
    completion_response,
    run_model_worker,
    saved_model_draft,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

SELECTION = {"provider": "test", "model": "test"}


async def _extract_once(service, response: str) -> None:
    async def execute(prepared, _owner):
        adapter = MockAdapter([completion_response(response)])
        async with CompletionService(adapter) as completion:
            result = await run_extraction(
                prepared, service=completion, bounded_executor=run_bounded
            )
        assert len(adapter.requests) == 1
        durable = encode_extraction_result(prepared, result)
        return durable.model_dump(mode="json"), durable.report.valid

    worker = ThreadWorker(service.queue, execute, policy=POLICY)
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)


@pytest.mark.parametrize(
    "output_choice",
    [None, {"max_output_tokens": None, "estimated_output_tokens": 2000}],
    ids=["default-output", "managed-output"],
)
async def test_saved_cq_model_to_extraction_review_and_modelling_handoff(
    model_http, output_choice
):
    client, service, database, state = model_http
    model_id = "research-model"
    original, source = await saved_model_draft(client, service, state, model_id)
    old_items = await database.thread_items.find(
        {
            "thread_id": model_id,
            "type": {"$in": ["attempt", "draft"]},
        }
    ).to_list(None)
    assert len(old_items) == 2

    question = {
        "id": "q1",
        "question": "Which named people petitioned?",
        "rationale": "Identify named petitioners.",
        "scope": "document",
    }
    decision = await client.post(
        f"/api/threads/{model_id}/cq-decisions",
        json={
            "operation_id": "choose-named-people",
            "expected_revision": original["revision"],
            "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
            "action": "reword",
            "results": [question],
            "reason": "Restrict the question to named people.",
        },
    )
    assert decision.status_code == 200, decision.text
    recipe = cq_first_recipe()
    recipe["stages"] = recipe["stages"][1:]
    recipe["stages"][0]["inputs"]["cqs"] = "prepared.cqs"
    state["prompt_yaml"] = yaml.safe_dump(recipe, sort_keys=False)
    model_body = {
        "expected_revision": decision.json()["revision"],
        "selection": SELECTION,
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{model_id}:initial",
        "prior_draft_item_id": source["item_id"],
        "cq_decision_item_id": "choose-named-people",
        **({"output_choice": output_choice} if output_choice is not None else {}),
    }
    preview = await client.post(
        f"/api/threads/{model_id}/model-preview", json=model_body
    )
    assert preview.status_code == 200, preview.text
    assert question["question"] in str(preview.json()["stages"][0]["messages"])
    queued = await client.post(
        f"/api/threads/{model_id}/model",
        json={
            **model_body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    model_thread = await service.repository.get(
        model_id, ThreadScope(project_id="rg", owner_id="alice")
    )
    prepared_model = await service.repository.prepared_for(model_thread)
    frozen = prepared_model.model_dump(mode="json")
    assert (
        frozen["inputs"]["reuse"]["selected_cqs"]["decision_item_id"]
        == "choose-named-people"
    )
    if output_choice is not None:
        assert frozen["inputs"]["execution"]["limits"]["max_output_tokens"] is None
        assert (
            frozen["inputs"]["execution"]["limits"]["estimated_output_tokens"]
            == output_choice["estimated_output_tokens"]
        )
    assert (
        prepared_input_sha256(prepared_model) == preview.json()["prepared_input_sha256"]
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
    revised = (await client.get(f"/api/threads/{model_id}")).json()
    assert revised["status"] == "needs_review"
    assert revised["current_draft"]["item_id"] != source["item_id"]
    for old in old_items:
        assert await database.thread_items.find_one({"_id": old["_id"]}) == old

    draft_ref = {
        "model_thread_id": model_id,
        "draft_item_id": revised["current_draft"]["item_id"],
        "draft_revision": revised["current_draft"]["revision"],
    }
    summary = await client.get("/api/threads/extraction-candidate", params=draft_ref)
    assert summary.status_code == 200, summary.text
    assert summary.json()["model_draft"] == draft_ref
    assert summary.json()["authority"] == "draft"
    assert summary.json()["release_authorized"] is False
    assert (
        await client.get(
            "/api/threads/extraction-candidate",
            params=draft_ref,
            headers={"x-test-owner": "bob"},
        )
    ).status_code == 404

    extraction_id = "research-extract"
    started = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": extraction_id,
            "task": "extraction",
            "branch": "proposal",
            "document_ids": ["s1"],
            "intent": "Extract the named petitioner.",
            "model_draft": draft_ref,
        },
    )
    assert started.status_code == 201, started.text
    assert started.json()["model_draft"] == draft_ref
    assert (
        await client.get(
            f"/api/threads/{extraction_id}", headers={"x-test-owner": "bob"}
        )
    ).status_code == 404
    pilot = await client.post(
        f"/api/threads/{extraction_id}/pilots",
        json={
            "pilot_id": "named-petitioner",
            "expected_revision": started.json()["revision"],
            "candidate_sha256": summary.json()["candidate_sha256"],
        },
    )
    assert pilot.status_code == 201, pilot.text
    assert pilot.json()["model_draft"] == draft_ref
    assert pilot.json()["counts"] == {"missing": 1}

    extraction_reply = json.dumps(
        {
            "summary": "Alice is named as a petitioner.",
            "abox": (
                f"<{EX}p1> a <{EX}Petition> .\n<{EX}p1> <{EX}petitioner> <{EX}alice> ."
            ),
            "evidence": [
                {
                    "subject_iri": EX + "p1",
                    "predicate_iri": EX + "petitioner",
                    "object": {"kind": "uri", "value": EX + "alice"},
                    "source_id": "s1",
                    "segment_id": "all",
                    "start": 0,
                    "end": 5,
                    "quote": "Alice",
                    "basis": "explicit",
                },
                {
                    "subject_iri": EX + "p1",
                    "predicate_iri": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                    "object": {"kind": "uri", "value": EX + "Petition"},
                    "source_id": "s1",
                    "segment_id": "all",
                    "start": 0,
                    "end": 5,
                    "quote": "Alice",
                    "basis": "explicit",
                },
            ],
        }
    )
    extract_body = {
        "expected_revision": started.json()["revision"],
        "document_id": "s1",
        "intent_item_id": f"{extraction_id}:initial",
        "candidate_sha256": summary.json()["candidate_sha256"],
        "selection": SELECTION,
        **({"output_choice": output_choice} if output_choice is not None else {}),
    }
    queued_extraction = await client.post(
        f"/api/threads/{extraction_id}/extract", json=extract_body
    )
    assert queued_extraction.status_code == 202, queued_extraction.text
    extraction_thread = await service.repository.get(
        extraction_id, ThreadScope(project_id="rg", owner_id="alice")
    )
    extraction_input = (
        await service.repository.prepared_for(extraction_thread)
    ).model_dump(mode="json")
    assert extraction_input["candidate"]["model_draft"] == draft_ref
    if output_choice is not None:
        assert extraction_input["max_output_tokens"] is None
        assert (
            extraction_input["estimated_output_tokens"]
            == output_choice["estimated_output_tokens"]
        )
    assert question["question"] in {
        cq["question"] for cq in extraction_input["candidate"]["contract"]["cqs"]
    }
    await _extract_once(service, extraction_reply)
    current = (await client.get(f"/api/threads/{extraction_id}")).json()
    assert current["status"] == "needs_review", current
    first_draft = await database.thread_items.find_one(
        {
            "thread_id": extraction_id,
            "item_id": current["current_draft"]["item_id"],
        }
    )
    hydrated_draft = await service.repository.item_for(
        extraction_thread, current["current_draft"]["item_id"]
    )
    assert (
        hydrated_draft.body.content.candidate_sha256
        == summary.json()["candidate_sha256"]
    )
    review = await client.post(
        f"/api/threads/{extraction_id}/extraction-review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": current["current_draft"]["item_id"],
            "draft_revision": current["current_draft"]["revision"],
            "decision": "changes_requested",
        },
    )
    assert review.status_code == 200, review.text
    note = await client.post(
        f"/api/threads/{extraction_id}/messages",
        json={
            "expected_revision": review.json()["thread"]["revision"],
            "message_id": "clarify-petitioner",
            "text": "Check whether Alice is the petitioner.",
        },
    )
    assert note.status_code == 200, note.text
    current = (await client.get(f"/api/threads/{extraction_id}")).json()
    retry = await client.post(
        f"/api/threads/{extraction_id}/extract",
        json={
            **extract_body,
            "expected_revision": current["revision"],
            "intent_item_id": "clarify-petitioner",
        },
    )
    assert retry.status_code == 202, retry.text
    await _extract_once(service, extraction_reply)
    current = (await client.get(f"/api/threads/{extraction_id}")).json()
    assert current["current_draft"]["item_id"] != first_draft["item_id"]
    assert (
        await database.thread_items.find_one({"_id": first_draft["_id"]}) == first_draft
    )
    reviewed = await client.post(
        f"/api/threads/{extraction_id}/extraction-review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": current["current_draft"]["item_id"],
            "draft_revision": current["current_draft"]["revision"],
            "decision": "reviewed",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    pilot_state = (
        await client.get(f"/api/threads/{extraction_id}/pilots/named-petitioner")
    ).json()
    assert pilot_state["counts"] == {"reviewed": 1}
    assert pilot_state["release_authorized"] is False

    source_thread = reviewed.json()["thread"]
    handoff = await client.post(
        f"/api/threads/{extraction_id}/modelling-exception",
        json={
            "expected_revision": source_thread["revision"],
            "new_thread_id": "research-return",
            "draft_item_id": source_thread["current_draft"]["item_id"],
            "draft_revision": source_thread["current_draft"]["revision"],
            "evidence_index": 0,
            "reason": "Review whether the petitioner relation matches Alice's source text.",
        },
    )
    assert handoff.status_code == 201, handoff.text
    assert handoff.json()["task"] == "datamodel"
    assert handoff.json()["documents"] == source_thread["documents"]
    carry = await database.thread_items.find_one(
        {
            "thread_id": "research-return",
            "type": "carry_forward",
        }
    )
    diagnostic = carry["body"]["context"]["extraction_exception"]
    assert diagnostic["model_draft"] == draft_ref
    assert diagnostic["candidate_sha256"] == summary.json()["candidate_sha256"]
    assert diagnostic["evidence"]["quote"] == "Alice"
    assert diagnostic["release_authorized"] is False
    assert (
        await client.get(
            "/api/threads/research-return", headers={"x-test-owner": "bob"}
        )
    ).status_code == 404
    assert await database.accepted_results.count_documents({}) == 0
