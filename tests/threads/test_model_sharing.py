"""Owner Share of reviewed model output through the existing accepted slot."""

from __future__ import annotations

import pytest

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.threads.acceptance import AcceptanceConflict
from datamodel_workflow.threads.models import AcceptCommand
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from datamodel_workflow.threads.worker import ThreadWorker
from tests.support.modelling import model_response, plan_response
from tests.support.modelling_actions import (
    POLICY,
    completion_response,
    run_model_worker,
)
from tests.support.threads import command, create_reviewable

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


async def reviewed_model(model_http, thread_id: str, *, source_ids=("s1",)):
    client, service, _database, state = model_http

    async def check(_repository, _scope, references):
        if any(
            reference in state.get("excluded_sources", set())
            for reference in references
        ):
            raise CorpusReadAccessDenied("source excluded")

    service.acceptance.check_sources = check
    created = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": thread_id,
            "task": "datamodel",
            "branch": "proposal",
            "document_ids": list(source_ids),
            "intent": "Model the selected petition.",
        },
    )
    assert created.status_code == 201, created.text
    state["fixtures"].append(
        [
            completion_response(plan_response()),
            completion_response(model_response()),
        ]
    )
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            "expected_revision": created.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": list(source_ids),
            "intent_item_id": f"{thread_id}:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    reviewed = await client.post(
        f"/api/threads/{thread_id}/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": current["current_draft"]["item_id"],
            "draft_revision": current["current_draft"]["revision"],
            "decision": "reviewed",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    return reviewed.json()


def share_body(thread, operation_id="share-model", expected=0):
    return {
        "operation_id": operation_id,
        "draft_item_id": thread["current_draft"]["item_id"],
        "draft_revision": thread["current_draft"]["revision"],
        "expected_accepted_revision": expected,
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_review_does_not_share_until_owner_explicitly_shares(model_http):
    client, service, database, state = model_http
    thread = await reviewed_model(model_http, "research-example")
    route = "/api/threads/research-example/share-example"
    review = await database.thread_items.find_one(
        {
            "thread_id": "research-example",
            "type": "model_review",
        }
    )
    draft = await database.thread_items.find_one(
        {
            "thread_id": "research-example",
            "item_id": thread["current_draft"]["item_id"],
        }
    )
    assert review["body"]["output_sha256"] == json_sha256(
        (await service.repository.decode_item(draft)).body.content.model_dump(
            mode="json", exclude_unset=True
        )
    )
    assert await database.accepted_results.count_documents({}) == 0
    assert (await client.get(route)).json() == {
        "eligible": True,
        "shared": False,
        "accepted_revision": 0,
    }
    assert (await client.get(route, headers={"x-test-owner": "bob"})).status_code == 404
    assert (
        await client.post(
            route,
            json=share_body(thread),
            headers={
                "x-test-owner": "bob",
            },
        )
    ).status_code == 404

    shared = await client.post(route, json=share_body(thread))
    assert shared.status_code == 200, shared.text
    assert shared.json()["accepted_revision"] == 1
    assert (await client.get(route)).json() == {
        "eligible": True,
        "shared": True,
        "accepted_revision": 1,
    }
    assert (await client.post(route, json=share_body(thread))).json() == shared.json()
    scope = AcceptedScope.model_validate(shared.json()["scope"])
    public = await service.acceptance.accepted_only(scope)
    assert set(public["content"]) == {"explanation", "tbox", "abox"}
    assert set(public) == {"content", "provenance", "revision", "accepted_at"}
    assert public["provenance"]["review_item_id"] == review["item_id"]
    assert public["provenance"]["output_sha256"] == review["body"]["output_sha256"]
    assert public["provenance"]["evidence_documents"] == [
        state["sources"]["s1"].document.model_dump(mode="json")
    ]
    assert (
        await service.repository.get(
            "research-example",
            ThreadScope(
                project_id="rg",
                owner_id="alice",
            ),
        )
    ).status == "accepted"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_share_replaces_exact_slot_only_with_expected_revision(model_http):
    client, _service, _database, _state = model_http
    first = await reviewed_model(model_http, "first-review")
    second = await reviewed_model(model_http, "second-review")
    first_route = "/api/threads/first-review/share-example"
    second_route = "/api/threads/second-review/share-example"
    assert (
        await client.post(
            first_route,
            json=share_body(
                first,
                operation_id="share-first",
            ),
        )
    ).status_code == 200
    stale = await client.post(
        second_route,
        json=share_body(
            second,
            operation_id="share-stale",
            expected=0,
        ),
    )
    assert stale.status_code == 409
    assert stale.json()["detail"] == {
        "code": "accepted_revision_conflict",
        "message": "Accepted example changed; refresh its revision and retry.",
        "current": {
            "kind": "accepted_slot",
            "current_revision": 1,
            "pending_operation": False,
        },
    }
    replay = await client.post(
        second_route,
        json=share_body(
            second,
            operation_id="share-stale",
            expected=0,
        ),
    )
    assert replay.json() == stale.json()
    replaced = await client.post(
        second_route,
        json=share_body(
            second,
            operation_id="share-second",
            expected=1,
        ),
    )
    assert replaced.status_code == 200, replaced.text
    assert replaced.json()["accepted_revision"] == 2
    assert (await client.get(first_route)).json() == {
        "eligible": True,
        "shared": False,
        "accepted_revision": 2,
    }
    assert (await client.get(second_route)).json() == {
        "eligible": True,
        "shared": True,
        "accepted_revision": 2,
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_share_requires_one_primary_and_matching_review_hash(model_http):
    client, _service, database, _state = model_http
    multiple = await reviewed_model(model_http, "two-source", source_ids=("s1", "s2"))
    assert (
        await client.post(
            "/api/threads/two-source/share-example", json=share_body(multiple)
        )
    ).status_code == 409
    single = await reviewed_model(model_http, "bad-hash")
    await database.thread_items.update_one(
        {"thread_id": "bad-hash", "type": "model_review"},
        {"$set": {"body.output_sha256": "0" * 64}},
    )
    corrupt = await client.post(
        "/api/threads/bad-hash/share-example", json=share_body(single)
    )
    assert corrupt.status_code == 500
    assert corrupt.json()["detail"]["code"] == "integrity_violation"
    await database.thread_items.update_one(
        {"thread_id": "bad-hash", "type": "model_review"},
        {"$unset": {"body.output_sha256": ""}},
    )
    missing_identity = await client.post(
        "/api/threads/bad-hash/share-example", json=share_body(single)
    )
    assert missing_identity.status_code == 500, missing_identity.text
    assert missing_identity.json()["detail"]["code"] == "integrity_violation"
    assert await database.accepted_results.find_one({"scope.task": "datamodel"}) is None
    wrong_draft = await client.post(
        "/api/threads/bad-hash/share-example",
        json={
            **share_body(single, operation_id="wrong-draft"),
            "draft_item_id": "another-draft",
        },
    )
    assert wrong_draft.status_code in {404, 409}


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "crash_step",
    [
        "claimed",
        "audit_written",
        "published",
        "share_finalized",
        "finalizing",
    ],
)
async def test_model_share_recovers_after_each_journal_boundary(model_http, crash_step):
    client, service, _database, _state = model_http
    thread = await reviewed_model(model_http, f"crash-{crash_step}")
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            f"crash-{crash_step}", ThreadScope(project_id="rg", owner_id="alice")
        )
    )
    request = AcceptCommand(
        project_id="rg",
        owner_id="alice",
        thread_id=f"crash-{crash_step}",
        document=prepared.inputs.evidence.sources[0].document,
        **share_body(thread, operation_id=f"share-{crash_step}"),
    )

    def crash(step):
        if step == crash_step:
            raise injected_failure

    injected_failure = RuntimeError("simulated crash")
    with pytest.raises(RuntimeError) as failure:
        await service.acceptance.share_model(request, after_step=crash)
    assert failure.value is injected_failure
    route = f"/api/threads/crash-{crash_step}/share-example"
    visible = (await client.get(route)).json()
    assert visible["shared"] is (
        crash_step
        in {
            "published",
            "share_finalized",
            "finalizing",
        }
    )
    result = await service.acceptance.recover(request.operation_id, request)
    assert result["accepted_revision"] == 1
    assert await service.acceptance.share_model(request) == result
    assert (await client.get(route)).json() == {
        "eligible": True,
        "shared": True,
        "accepted_revision": 1,
    }
    items = await service.repository.items_for(request.thread_id, request)
    assert len([item for item in items if item.type == "accepted"]) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_model_share_never_finalizes_an_unpublished_mismatched_slot(model_http):
    _client, service, database, _state = model_http
    thread = await reviewed_model(model_http, "lost-pending")
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            "lost-pending", ThreadScope(project_id="rg", owner_id="alice")
        )
    )
    request = AcceptCommand(
        project_id="rg",
        owner_id="alice",
        thread_id="lost-pending",
        document=prepared.inputs.evidence.sources[0].document,
        **share_body(thread, operation_id="share-lost-pending"),
    )

    def stop_after_audit(step):
        if step == "audit_written":
            raise injected_failure

    injected_failure = RuntimeError("simulated crash")
    with pytest.raises(RuntimeError) as failure:
        await service.acceptance.share_model(request, after_step=stop_after_audit)
    assert failure.value is injected_failure
    await database.accepted_results.update_one(
        {"scope.task": "datamodel"},
        {"$set": {"pending_operation_id": "another-operation"}},
    )
    with pytest.raises(AcceptanceConflict):
        await service.acceptance.recover(request.operation_id, request)
    assert (
        await database.acceptance_operations.find_one(
            {
                "_id": request.operation_id,
                "state": "complete",
            }
        )
        is None
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_revoked_source_keeps_pending_share_hidden_and_worker_recovery_continues(
    model_http,
):
    client, service, _database, state = model_http
    thread = await reviewed_model(model_http, "pending-share")
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            "pending-share", ThreadScope(project_id="rg", owner_id="alice")
        )
    )
    document = prepared.inputs.evidence.sources[0].document
    request = AcceptCommand(
        project_id="rg",
        owner_id="alice",
        thread_id="pending-share",
        document=document,
        **share_body(thread, operation_id="a-model-share"),
    )

    def stop_after_slot(step):
        if step == "slot_written":
            raise injected_failure

    injected_failure = RuntimeError("simulated crash")
    with pytest.raises(RuntimeError) as failure:
        await service.acceptance.share_model(request, after_step=stop_after_slot)
    assert failure.value is injected_failure
    route = "/api/threads/pending-share/share-example"
    assert (await client.get(route)).json() == {
        "eligible": True,
        "shared": False,
        "accepted_revision": 0,
    }

    scope, annotation, _ = await create_reviewable(
        service.repository,
        thread_id="annotation-pending",
    )
    annotation_request = command(
        "annotation-pending", annotation, operation_id="z-annotation-accept"
    )

    def stop_after_prepare(step):
        if step == "prepared":
            raise injected_failure

    injected_failure = RuntimeError("simulated crash")
    with pytest.raises(RuntimeError) as failure:
        await service.acceptance.accept(
            annotation_request, after_step=stop_after_prepare
        )
    assert failure.value is injected_failure
    state["excluded_sources"] = {document}
    with pytest.raises(AcceptanceConflict):
        await service.acceptance.recover(request.operation_id, scope)
    worker = ThreadWorker(
        service.queue, lambda *_args: None, policy=POLICY, acceptance=service.acceptance
    )
    await worker.recover()
    assert (
        await service.acceptance.accepted_only(
            AcceptedScope(
                project_id="rg",
                branch="main",
                task="annotation",
                snapshot_sha256="b" * 64,
                document=annotation,
            )
        )
    ) is not None
    assert (await client.get(route)).json()["shared"] is False

    state["excluded_sources"] = set()
    result = await service.acceptance.recover(request.operation_id, scope)
    assert result["accepted_revision"] == 1
    assert (await client.get(route)).json()["shared"] is True
