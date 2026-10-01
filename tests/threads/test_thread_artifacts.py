"""Independent artifact drafts stay in the shared modelling thread history."""

from __future__ import annotations

import json

import pytest

from datamodel_workflow.core.content_hash import json_sha256
from tests.support.modelling import (
    artifact_recipe,
    artifact_response,
    assessment_recipe,
    assessment_response,
    plan_response,
    verification_recipe,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
KINDS = ("tbox", "abox", "shacl")
CHECK_KINDS = ("verification", "assessment")


def check_responses(kind: str) -> list:
    responses = [
        completion_response(plan_response()),
        *(completion_response(artifact_response(part)) for part in KINDS),
    ]
    if kind == "assessment":
        responses.append(completion_response(assessment_response()))
    return responses


def run_body(
    thread_id: str,
    revision: int,
    *,
    message_id: str | None = None,
    prior_draft_item_id: str | None = None,
) -> dict[str, object]:
    return {
        "expected_revision": revision,
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": message_id or f"{thread_id}:initial",
        **({"prior_draft_item_id": prior_draft_item_id} if prior_draft_item_id else {}),
    }


@pytest.mark.parametrize("kind", KINDS)
async def test_independent_artifact_review_is_exact_and_has_no_model_authority(
    model_http,
    kind: str,
) -> None:
    client, service, database, state = model_http
    thread_id = f"{kind}-thread"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = artifact_recipe(kind)
    state["fixtures"].append([completion_response(artifact_response(kind))])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_review"
    draft_id = current["current_draft"]["item_id"]
    draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": draft_id}
    )
    content = (await service.repository.decode_item(draft)).body.content.model_dump(
        mode="json"
    )
    assert content["kind"] == kind and content["selected_artifact_stage_id"] == kind
    assert content["stages"][-1]["candidate"] is None
    assert content.get("selected_model_stage_id") is None
    before = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": draft_id,
            "draft_revision": 1,
            "decision": "reviewed",
        },
        headers={"x-test-owner": "bob"},
    )
    assert before.status_code == 404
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
            "type": "artifact_review",
            "body.draft_item_id": draft_id,
        }
    )
    assert receipt["body"]["artifact_kind"] == kind
    assert receipt["body"]["artifact_stage_id"] == kind
    assert receipt["body"]["input_sha256"] == content["input_sha256"]
    assert receipt["body"]["prompt_sha256"] == content["prompt_sha256"]
    assert receipt["body"]["output_sha256"] == json_sha256(content)
    assert receipt["body"]["proposal_sha256"] == json_sha256(
        content["stages"][-1]["proposal"]
    )
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": thread_id,
                "type": "model_review",
            }
        )
        == 0
    )
    stale = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": draft_id,
            "draft_revision": 1,
            "decision": "reviewed",
        },
    )
    assert stale.status_code == 409
    extract = await client.get(
        "/api/threads/extraction-candidate",
        params={
            "model_thread_id": thread_id,
            "draft_item_id": draft_id,
            "draft_revision": 1,
        },
    )
    assert extract.status_code == 422
    assert (
        extract.json()["detail"]["code"] == "extraction.draft.model_proposal_required"
    )
    assert "model proposal" in extract.text.lower()


@pytest.mark.parametrize("kind", KINDS)
async def test_invalid_artifact_can_request_changes_without_proposal_authority(
    model_http,
    kind: str,
) -> None:
    client, service, database, state = model_http
    thread_id = f"{kind}-invalid"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = artifact_recipe(kind)
    state["fixtures"].append([completion_response("{}")])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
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
            "decision": "reviewed",
        },
    )
    assert rejected.status_code == 409
    change = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": draft_id,
            "draft_revision": 1,
            "decision": "changes_requested",
        },
    )
    assert change.status_code == 200, change.text
    receipt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "type": "artifact_review",
            "body.draft_item_id": draft_id,
        }
    )
    assert receipt["body"]["artifact_kind"] == kind
    assert receipt["body"]["output_sha256"]
    assert "proposal_sha256" not in receipt["body"]
    relinked = await client.put(
        f"/api/threads/{thread_id}/documents",
        json={
            "expected_revision": change.json()["revision"],
            "document_ids": ["s1"],
        },
    )
    assert relinked.status_code == 200, relinked.text
    assert [item["document_id"] for item in relinked.json()["documents"]] == ["s1"]


@pytest.mark.parametrize("kind", CHECK_KINDS)
async def test_checked_or_assessed_artifact_review_binds_exact_output_without_model_authority(
    model_http,
    kind: str,
) -> None:
    client, service, database, state = model_http
    thread_id = f"{kind}-thread"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = (
        verification_recipe() if kind == "verification" else assessment_recipe()
    )
    state["fixtures"].append(check_responses(kind))
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_review"
    draft_id = current["current_draft"]["item_id"]
    draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": draft_id}
    )
    content = (await service.repository.decode_item(draft)).body.content.model_dump(
        mode="json"
    )
    stage_id = "verify_abox" if kind == "verification" else "ai_review"
    assert content["kind"] == kind
    assert content["selected_artifact_stage_id"] == stage_id
    assert content["stages"][-1]["proposal_kind"] == kind
    proposal = content["stages"][-1]["proposal"]
    abox = next(
        stage["proposal"]
        for stage in content["stages"]
        if stage["proposal_kind"] == "abox"
    )
    if kind == "verification":
        assert proposal["contract_report"]
        assert proposal["abox"]["sha256"] == json_sha256(abox)
    else:
        assert proposal["assessment"]
        assert proposal["target"]["sha256"] == json_sha256(abox)
    assert content.get("selected_model_stage_id") is None
    review_body = {
        "expected_revision": current["revision"],
        "draft_item_id": draft_id,
        "draft_revision": 1,
        "decision": "reviewed",
    }
    other_owner = await client.post(
        f"/api/threads/{thread_id}/review",
        json=review_body,
        headers={"x-test-owner": "bob"},
    )
    assert other_owner.status_code == 404
    reviewed = await client.post(f"/api/threads/{thread_id}/review", json=review_body)
    assert reviewed.status_code == 200, reviewed.text
    receipt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "type": "artifact_review",
            "body.draft_item_id": draft_id,
        }
    )
    assert receipt["body"]["artifact_kind"] == kind
    assert receipt["body"]["artifact_stage_id"] == stage_id
    assert receipt["body"]["input_sha256"] == content["input_sha256"]
    assert receipt["body"]["prompt_sha256"] == content["prompt_sha256"]
    assert receipt["body"]["output_sha256"] == json_sha256(content)
    assert receipt["body"]["proposal_sha256"] == json_sha256(
        content["stages"][-1]["proposal"]
    )
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": thread_id,
                "type": "model_review",
            }
        )
        == 0
    )
    stale = await client.post(f"/api/threads/{thread_id}/review", json=review_body)
    assert stale.status_code == 409
    extract = await client.get(
        "/api/threads/extraction-candidate",
        params={
            "model_thread_id": thread_id,
            "draft_item_id": draft_id,
            "draft_revision": 1,
        },
    )
    assert extract.status_code == 422
    assert (
        extract.json()["detail"]["code"] == "extraction.draft.model_proposal_required"
    )
    assert "model proposal" in extract.text.lower()


@pytest.mark.parametrize("kind", CHECK_KINDS)
async def test_incomplete_checked_or_assessed_run_can_request_changes(
    model_http, kind: str
) -> None:
    client, service, database, state = model_http
    thread_id = f"{kind}-incomplete"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = (
        verification_recipe() if kind == "verification" else assessment_recipe()
    )
    responses = check_responses(kind)
    responses[-1] = completion_response("{}")
    state["fixtures"].append(responses)
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_input"
    draft_id = current["current_draft"]["item_id"]
    reviewed = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": draft_id,
            "draft_revision": 1,
            "decision": "reviewed",
        },
    )
    assert reviewed.status_code == 409
    change = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": draft_id,
            "draft_revision": 1,
            "decision": "changes_requested",
        },
    )
    assert change.status_code == 200, change.text
    receipt = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "type": "artifact_review",
            "body.draft_item_id": draft_id,
        }
    )
    assert receipt["body"]["artifact_kind"] == kind
    assert receipt["body"]["output_sha256"]
    assert "proposal_sha256" not in receipt["body"]


@pytest.mark.parametrize("kind", CHECK_KINDS)
async def test_checked_or_assessed_correction_carries_exact_prior_artifact(
    model_http,
    kind: str,
) -> None:
    client, service, database, state = model_http
    thread_id = f"{kind}-correction"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = (
        verification_recipe() if kind == "verification" else assessment_recipe()
    )
    state["fixtures"].append(check_responses(kind))
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    draft_id = current["current_draft"]["item_id"]
    draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": draft_id}
    )
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": current["revision"],
            "message_id": "refine-findings",
            "text": "Check the source evidence before revising these findings.",
        },
    )
    assert note.status_code == 200, note.text
    revised = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            note.json()["revision"],
            message_id="refine-findings",
            prior_draft_item_id=draft_id,
        ),
    )
    assert revised.status_code == 202, revised.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": thread_id})
            )
        )
    ).model_dump(mode="json")
    prior = frozen["inputs"]["instruction"]["prior_proposal"]
    assert prior["artifact_ref"] == f"{thread_id}/{draft_id}/1"
    assert prior["artifact_kind"] == kind
    assert (
        prior["artifact"]
        == (await service.repository.decode_item(draft)).body.content.model_dump(
            mode="json"
        )["stages"][-1]["proposal"]
    )
    assert prior.get("model") is None


@pytest.mark.parametrize("kind", ("tbox", "abox"))
async def test_revision_carries_exact_partial_across_reload_and_preserves_old_attempt(
    model_http,
    kind: str,
) -> None:
    client, service, database, state = model_http
    thread_id = f"{kind}-revision"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = artifact_recipe(kind)
    state["fixtures"].append([completion_response(artifact_response(kind))])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    old_draft_id = current["current_draft"]["item_id"]
    old_draft = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": old_draft_id}
    )
    old_attempt = await database.thread_items.find_one(
        {"thread_id": thread_id, "item_id": current["current_attempt_id"]}
    )
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": current["revision"],
            "message_id": "revise-tbox",
            "text": "Clarify the petitioner property in the TBox proposal.",
        },
    )
    assert note.status_code == 200, note.text
    preview = await client.post(
        f"/api/threads/{thread_id}/model-preview",
        json=run_body(
            thread_id,
            note.json()["revision"],
            message_id="revise-tbox",
            prior_draft_item_id=old_draft_id,
        ),
    )
    assert preview.status_code == 200, preview.text
    revised = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **run_body(
                thread_id,
                note.json()["revision"],
                message_id="revise-tbox",
                prior_draft_item_id=old_draft_id,
            ),
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert revised.status_code == 202, revised.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": thread_id})
            )
        )
    ).model_dump(mode="json")
    prior = frozen["inputs"]["instruction"]["prior_proposal"]
    assert prior["artifact_ref"] == f"{thread_id}/{old_draft_id}/1"
    assert prior["artifact_kind"] == kind
    assert (
        prior["artifact"]
        == (await service.repository.decode_item(old_draft)).body.content.model_dump(
            mode="json"
        )["stages"][-1]["proposal"]
    )
    assert prior.get("model") is None
    next_payload = json.loads(artifact_response(kind))
    next_payload["summary"] = "Clarified petitioner property."
    state["fixtures"].append([completion_response(json.dumps(next_payload))])
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    assert current["status"] == "needs_review"
    second_draft_id = current["current_draft"]["item_id"]
    assert second_draft_id != old_draft_id
    second_draft = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": second_draft_id,
        }
    )
    assert await database.thread_items.find_one({"_id": old_draft["_id"]}) == old_draft
    assert (
        await database.thread_items.find_one({"_id": old_attempt["_id"]}) == old_attempt
    )
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": current["revision"],
            "message_id": "another-revision",
            "text": "Check the property domain again.",
        },
    )
    assert note.status_code == 200, note.text
    third = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            note.json()["revision"],
            message_id="another-revision",
            prior_draft_item_id=second_draft_id,
        ),
    )
    assert third.status_code == 202, third.text
    state["fixtures"].append([completion_response("{}")])
    await run_model_worker(service, state)
    invalid = (await client.get(f"/api/threads/{thread_id}")).json()
    assert invalid["status"] == "needs_input"
    invalid_id = invalid["current_draft"]["item_id"]
    change = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": invalid["revision"],
            "draft_item_id": invalid_id,
            "draft_revision": 1,
            "decision": "changes_requested",
        },
    )
    assert change.status_code == 200, change.text
    compacted = await client.post(
        f"/api/threads/{thread_id}/compact",
        json={
            "expected_revision": change.json()["revision"],
            "operation_id": f"{kind}-invalid-compaction",
        },
    )
    assert compacted.status_code == 200, compacted.text
    fork_id = f"{kind}-after-invalid"
    forked = await client.post(
        f"/api/threads/{thread_id}/continue-in-new-thread",
        json={
            "expected_revision": compacted.json()["revision"],
            "new_thread_id": fork_id,
        },
    )
    assert forked.status_code == 201, forked.text
    continued = await client.post(
        f"/api/threads/{fork_id}/model",
        json=run_body(
            fork_id,
            forked.json()["revision"],
        ),
    )
    assert continued.status_code == 202, continued.text
    fork_prepared = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": fork_id})
            )
        )
    ).model_dump(mode="json")
    fork_prior = fork_prepared["inputs"]["instruction"]["prior_proposal"]
    assert fork_prior["artifact_ref"] == f"{thread_id}/{second_draft_id}/1"
    assert fork_prior["artifact_kind"] == kind
    assert (
        fork_prior["artifact"]
        == (await service.repository.decode_item(second_draft)).body.content.model_dump(
            mode="json"
        )["stages"][-1]["proposal"]
    )
    assert fork_prior.get("model") is None
    assert (
        "Check the property domain again."
        in fork_prepared["inputs"]["instruction"]["correction"]
    )
    note = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": compacted.json()["revision"],
            "message_id": "fix-invalid-partial",
            "text": "Keep the last valid artifact and resolve the missing proposal.",
        },
    )
    assert note.status_code == 200, note.text
    fourth = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            note.json()["revision"],
            message_id="fix-invalid-partial",
            prior_draft_item_id=invalid_id,
        ),
    )
    assert fourth.status_code == 202, fourth.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": thread_id})
            )
        )
    ).model_dump(mode="json")
    prior = frozen["inputs"]["instruction"]["prior_proposal"]
    assert prior["artifact_ref"] == f"{thread_id}/{second_draft_id}/1"
    assert prior["artifact_kind"] == kind
    assert (
        prior["artifact"]
        == (await service.repository.decode_item(second_draft)).body.content.model_dump(
            mode="json"
        )["stages"][-1]["proposal"]
    )
    assert prior.get("model") is None
