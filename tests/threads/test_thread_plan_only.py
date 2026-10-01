"""Independent plans run, review, correct and feed models through existing HTTP owners."""

import json

import pytest
from rdflib import Graph
from rdflib.namespace import PROV

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    selected_proposals,
)
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.modelling_drafts import reviewed_model_output
from datamodel_workflow.threads.repository import ThreadConflict
from tests.support.modelling import model_response, plan_response
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)
from tests.support.plan import model_from_saved_plan_recipe, plan_only_recipe

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def run_body(thread_id: str, revision: int, **choices) -> dict:
    return {
        "expected_revision": revision,
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        **choices,
    }


def review_body(thread: dict, *, decision: str = "reviewed") -> dict:
    return {
        "expected_revision": thread["revision"],
        "draft_item_id": thread["current_draft"]["item_id"],
        "draft_revision": thread["current_draft"]["revision"],
        "decision": decision,
    }


async def test_plan_review_correction_and_exact_reuse_into_model(model_http) -> None:
    client, service, database, state = model_http
    thread_id = "independent-plan"
    started = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = plan_only_recipe()
    preview = await client.post(
        f"/api/threads/{thread_id}/model-preview",
        json=run_body(thread_id, started["revision"]),
    )
    assert preview.status_code == 200, preview.text
    assert [stage["stage_id"] for stage in preview.json()["stages"]] == ["plan"]
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            started["revision"],
            expected_prepared_sha256=preview.json()["prepared_input_sha256"],
        ),
    )
    assert queued.status_code == 202, queued.text
    state["fixtures"].append([completion_response(plan_response())])
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    draft_id = current["current_draft"]["item_id"]
    original_draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": draft_id}
    )
    original_attempt = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": current["current_attempt_id"]}
    )
    content = (
        await service.repository.decode_item(original_draft)
    ).body.content.model_dump(mode="json")
    assert current["status"] == "needs_review" and content["kind"] == "plan"
    assert (
        content["selected_artifact_stage_id"] == "plan" and content["report"]["valid"]
    )
    assert "selected_model_stage_id" not in content
    assert len(state["calls"][0]) == 1

    foreign = await client.post(
        f"/api/threads/{thread_id}/review",
        json=review_body(current),
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    stale = await client.post(
        f"/api/threads/{thread_id}/review",
        json={**review_body(current), "expected_revision": current["revision"] - 1},
    )
    assert stale.status_code == 409
    reviewed = await client.post(
        f"/api/threads/{thread_id}/review", json=review_body(current)
    )
    assert reviewed.status_code == 200, reviewed.text
    receipt = await database.thread_items.find_one(
        {"thread_id": thread_id, "type": "artifact_review"}
    )
    assert (
        receipt["body"]["artifact_kind"] == "plan"
        and receipt["body"]["artifact_stage_id"] == "plan"
    )
    assert receipt["body"]["proposal_sha256"] == json_sha256(
        content["stages"][0]["proposal"]
    )
    assert receipt["body"]["output_sha256"] == json_sha256(content)
    assert (
        await database.thread_items.count_documents(
            {"thread_id": thread_id, "type": "model_review"}
        )
        == 0
    )

    # Publishing and accepted model examples use this same reviewed-model gate.
    with pytest.raises(ThreadConflict) as denied:
        await reviewed_model_output(
            service.repository,
            thread_id,
            ThreadScope(project_id="rg", owner_id="alice"),
            draft_item_id=draft_id,
            draft_revision=1,
        )
    assert (
        denied.value.current.thread_id == thread_id
        and denied.value.current.status == "accepted"
    )
    extraction = await client.get(
        "/api/threads/extraction-candidate",
        params={
            "model_thread_id": thread_id,
            "draft_item_id": draft_id,
            "draft_revision": 1,
        },
    )
    assert (
        extraction.status_code == 422
        and extraction.json()["detail"]["code"]
        == "extraction.draft.model_proposal_required"
    )
    reopened = await client.get(f"/api/threads/{thread_id}/continuation-preview")
    assert reopened.status_code == 200, reopened.text
    assert (
        reopened.json()["current_draft"]["artifact"] == content["stages"][0]["proposal"]
    )
    assert reopened.json()["current_draft"]["plan"] is None
    assert reopened.json()["current_draft"]["model"] is None
    assert reopened.json()["questions"][0]["question"]["question"] == "Who petitioned?"
    provenance = await client.get(
        f"/api/threads/{thread_id}/drafts/{draft_id}/provenance", params={"revision": 1}
    )
    assert provenance.status_code == 200, provenance.text
    graph = Graph().parse(data=provenance.json()["content"], format="nt")
    assert list(graph.triples((None, PROV.wasGeneratedBy, None)))
    assert receipt["item_id"] in provenance.json()["content"]

    continued = await client.post(
        f"/api/threads/{thread_id}/continue",
        json={"expected_revision": reviewed.json()["revision"]},
    )
    assert continued.status_code == 200, continued.text
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": continued.json()["revision"],
            "message_id": "revise-plan",
            "text": "Ask which named people petitioned.",
        },
    )
    assert note.status_code == 200, note.text
    correction_body = run_body(
        thread_id,
        note.json()["revision"],
        intent_item_id="revise-plan",
        prior_draft_item_id=draft_id,
    )
    next_preview = await client.post(
        f"/api/threads/{thread_id}/model-preview", json=correction_body
    )
    assert next_preview.status_code == 200, next_preview.text
    assert "Who petitioned?" in str(next_preview.json()["stages"][0]["messages"])
    assert "Ask which named people petitioned." in str(
        next_preview.json()["stages"][0]["messages"]
    )
    revised_run = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **correction_body,
            "expected_prepared_sha256": next_preview.json()["prepared_input_sha256"],
        },
    )
    assert revised_run.status_code == 202, revised_run.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": thread_id})
            )
        )
    ).model_dump(mode="json")
    assert (
        frozen["inputs"]["instruction"]["prior_proposal"]["artifact"]
        == content["stages"][0]["proposal"]
    )
    assert frozen["inputs"]["instruction"]["prior_proposal"]["plan"] is None
    assert frozen["inputs"]["instruction"]["prior_proposal"]["artifact_kind"] == "plan"
    assert frozen["inputs"]["instruction"]["prior_proposal"]["model"] is None
    revised = json.loads(plan_response())
    revised["questions"][0]["question"] = "Which named people petitioned?"
    state["fixtures"].append([completion_response(json.dumps(revised))])
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    revised_draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": current["current_draft"]["item_id"]}
    )
    assert (
        await service.repository.decode_item(revised_draft)
    ).body.content.model_dump(mode="json")["cq_changes"][0]["kind"] == "revised"
    assert (
        await service.repository.decode_item(revised_draft)
    ).body.content.model_dump(mode="json")["cq_changes"][0]["previous"][
        "question"
    ] == "Who petitioned?"

    # Reuse the original exact plan after a correction, without rerunning planning.
    menu = await client.get(
        f"/api/threads/{thread_id}/saved-artifacts", params={"kind": "plan"}
    )
    assert menu.status_code == 200, menu.text
    candidate = next(
        row for row in menu.json()["items"] if row["selector"]["item_id"] == draft_id
    )
    state["prompt_yaml"] = model_from_saved_plan_recipe()
    recipient_id = "model-from-independent-plan"
    recipient = await start_model_thread(client, recipient_id)
    reuse_body = run_body(
        recipient_id,
        recipient["revision"],
        artifact_inputs={"saved_plan": candidate["selector"]},
    )
    reuse_preview = await client.post(
        f"/api/threads/{recipient_id}/model-preview", json=reuse_body
    )
    assert reuse_preview.status_code == 200, reuse_preview.text
    assert [stage["stage_id"] for stage in reuse_preview.json()["stages"]] == ["turtle"]
    assert "Who petitioned?" in str(reuse_preview.json()["stages"][0]["messages"])
    queued_model = await client.post(
        f"/api/threads/{recipient_id}/model",
        json={
            **reuse_body,
            "expected_prepared_sha256": reuse_preview.json()["prepared_input_sha256"],
        },
    )
    assert queued_model.status_code == 202, queued_model.text
    state["fixtures"].append([completion_response(model_response())])
    await run_model_worker(service, state)
    recipient = (await client.get(f"/api/threads/{recipient_id}")).json()
    recipient_draft = await database.thread_items.find_one(
        {"thread_id": recipient_id, "item_id": recipient["current_draft"]["item_id"]}
    )
    frozen = await service.repository.prepared_for(
        await service.repository.get(
            recipient_id, ThreadScope(project_id="rg", owner_id="alice")
        )
    )
    selected = selected_proposals(
        frozen,
        ModellingOutput.model_validate_json(
            json.dumps(
                (
                    await service.repository.decode_item(recipient_draft)
                ).body.content.model_dump(mode="json")
            )
        ),
    )
    assert selected.plan.model_dump(mode="json") == content["stages"][0]["proposal"]
    assert selected.model is not None and recipient["status"] == "needs_review"
    assert [len(calls) for calls in state["calls"]] == [1, 1, 1]
    assert frozen.inputs.reuse.selected_artifacts[0].origin.item_id == draft_id
    model_review = await client.post(
        f"/api/threads/{recipient_id}/review", json=review_body(recipient)
    )
    assert model_review.status_code == 200, model_review.text

    async def permitted_sources(repository, scope, references):
        assert repository is service.repository and scope == ThreadScope(
            project_id="rg", owner_id="alice"
        )
        assert set(references) == {
            source.document for source in state["sources"].values()
        }

    accepted_model = await reviewed_model_output(
        service.repository,
        recipient_id,
        ThreadScope(project_id="rg", owner_id="alice"),
        draft_item_id=recipient["current_draft"]["item_id"],
        draft_revision=1,
        check_frozen_sources=permitted_sources,
    )
    assert (
        accepted_model.output.kind == "datamodel"
        and accepted_model.selected.plan == selected.plan
    )
    linked_provenance = await client.get(
        f"/api/threads/{recipient_id}/drafts/{recipient['current_draft']['item_id']}/provenance",
        params={"revision": 1},
    )
    assert linked_provenance.status_code == 200, linked_provenance.text
    assert candidate["selector"]["sha256"] in linked_provenance.json()["content"]
    assert (
        await database.thread_items.find_one({"_id": original_draft["_id"]})
        == original_draft
    )
    assert (
        await database.thread_items.find_one({"_id": original_attempt["_id"]})
        == original_attempt
    )


async def test_invalid_plan_review_and_correction_retain_original_audit(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread_id = "invalid-independent-plan"
    started = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = plan_only_recipe()
    queued = await client.post(
        f"/api/threads/{thread_id}/model", json=run_body(thread_id, started["revision"])
    )
    assert queued.status_code == 202, queued.text
    state["fixtures"].append(
        [completion_response('{"summary":"Incomplete", "questions":[]}')]
    )
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    original = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": current["current_draft"]["item_id"]}
    )
    assert (
        current["status"] == "needs_input"
        and (await service.repository.decode_item(original)).body.content.model_dump(
            mode="json"
        )["kind"]
        == "plan"
    )
    rejected = await client.post(
        f"/api/threads/{thread_id}/review", json=review_body(current)
    )
    assert rejected.status_code == 409
    changes = await client.post(
        f"/api/threads/{thread_id}/review",
        json=review_body(current, decision="changes_requested"),
    )
    assert changes.status_code == 200, changes.text
    receipt = await database.thread_items.find_one(
        {"thread_id": thread_id, "type": "artifact_review"}
    )
    assert (
        receipt["body"]["artifact_kind"] == "plan"
        and "proposal_sha256" not in receipt["body"]
    )
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": changes.json()["revision"],
            "message_id": "fix-plan",
            "text": "Supply a complete question about petitioners.",
        },
    )
    assert note.status_code == 200, note.text
    corrected = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            note.json()["revision"],
            intent_item_id="fix-plan",
            prior_draft_item_id=original["item_id"],
        ),
    )
    assert corrected.status_code == 202, corrected.text
    state["fixtures"].append([completion_response(plan_response())])
    await run_model_worker(service, state)
    final = (await client.get(f"/api/threads/{thread_id}")).json()
    assert (
        final["status"] == "needs_review"
        and final["current_draft"]["item_id"] != original["item_id"]
    )
    assert await database.thread_items.find_one({"_id": original["_id"]}) == original


async def test_terminal_plan_gate_resumes_without_replay_or_final_review(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread_id = "gated-independent-plan"
    started = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = plan_only_recipe(review_after=True)
    state["fixtures"].append([completion_response(plan_response())])
    queued = await client.post(
        f"/api/threads/{thread_id}/model", json=run_body(thread_id, started["revision"])
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    paused = (await client.get(f"/api/threads/{thread_id}")).json()
    assert (
        paused["current_draft"] is None
        and paused["pending_stage_review"]["stage_id"] == "plan"
    )
    continued = await client.post(
        f"/api/threads/{thread_id}/stage-review",
        json={
            "expected_revision": paused["revision"],
            "operation_id": "continue-plan",
            **paused["pending_stage_review"],
            "decision": "continue",
        },
    )
    assert continued.status_code == 200, continued.text
    state["fixtures"].append([])
    await run_model_worker(service, state)
    final = (await client.get(f"/api/threads/{thread_id}")).json()
    assert final["status"] == "needs_review" and final["current_draft"]
    assert final["current_attempt_id"] == paused["current_attempt_id"]
    assert [len(calls) for calls in state["calls"]] == [1, 0]
    assert (
        await database.thread_items.count_documents(
            {"thread_id": thread_id, "type": "artifact_review"}
        )
        == 0
    )


async def test_independent_plan_replaces_prior_model_question_view_and_review(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread_id = "model-to-independent-plan"
    started = await start_model_thread(client, thread_id)
    queued = await client.post(
        f"/api/threads/{thread_id}/model", json=run_body(thread_id, started["revision"])
    )
    assert queued.status_code == 202, queued.text
    state["fixtures"].append(
        [completion_response(plan_response()), completion_response(model_response())]
    )
    await run_model_worker(service, state)
    model = (await client.get(f"/api/threads/{thread_id}")).json()
    reviewed = await client.post(
        f"/api/threads/{thread_id}/review", json=review_body(model)
    )
    assert reviewed.status_code == 200, reviewed.text
    continued = await client.post(
        f"/api/threads/{thread_id}/continue",
        json={"expected_revision": reviewed.json()["revision"]},
    )
    assert continued.status_code == 200, continued.text
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": continued.json()["revision"],
            "message_id": "new-plan",
            "text": "Plan a new question about the petition's outcome.",
        },
    )
    assert note.status_code == 200, note.text
    state["prompt_yaml"] = plan_only_recipe()
    queued_plan = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            note.json()["revision"],
            intent_item_id="new-plan",
            prior_draft_item_id=model["current_draft"]["item_id"],
        ),
    )
    assert queued_plan.status_code == 202, queued_plan.text
    revised = json.loads(plan_response())
    revised["questions"] = [
        {
            "id": "q2",
            "question": "What was the petition's outcome?",
            "rationale": "The new intent concerns the outcome rather than the petitioners.",
        }
    ]
    state["fixtures"].append([completion_response(json.dumps(revised))])
    await run_model_worker(service, state)
    plan = (await client.get(f"/api/threads/{thread_id}")).json()
    assert plan["status"] == "needs_review"
    context = await client.get(f"/api/threads/{thread_id}/continuation-preview")
    assert context.status_code == 200, context.text
    assert [row["question"]["id"] for row in context.json()["questions"]] == ["q2"]
    assert context.json()["questions"][0]["status"] == "unlinked_unassessed"
    assert context.json()["current_draft"]["model"] is None
    assert context.json()["current_draft"]["review"] is None
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": plan["revision"],
            "message_id": "revise-new-plan",
            "text": "Keep the outcome question and explain unresolved evidence.",
        },
    )
    assert note.status_code == 200, note.text
    correction = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            note.json()["revision"],
            intent_item_id="revise-new-plan",
            prior_draft_item_id=plan["current_draft"]["item_id"],
        ),
    )
    assert correction.status_code == 202, correction.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": thread_id})
            )
        )
    ).model_dump(mode="json")
    prior = frozen["inputs"]["instruction"]["prior_proposal"]
    assert prior["model"] is None and prior["plan"] is None
    assert (
        prior["artifact_kind"] == "plan"
        and prior["artifact"]["questions"][0]["id"] == "q2"
    )
    state["fixtures"].append([completion_response(json.dumps(revised))])
    await run_model_worker(service, state)
    corrected = (await client.get(f"/api/threads/{thread_id}")).json()
    draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": corrected["current_draft"]["item_id"]}
    )
    assert (await service.repository.decode_item(draft)).body.content.model_dump(
        mode="json"
    )["kind"] == "plan" and (
        await service.repository.decode_item(draft)
    ).body.content.model_dump(mode="json")["cq_changes"] == []
