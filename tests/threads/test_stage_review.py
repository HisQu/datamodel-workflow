"""A human stage gate resumes one frozen attempt without replaying its provider prefix."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_execution

from copy import deepcopy

import pytest
import yaml
from gta.completion import CompletionService, MockAdapter
from rdflib import Graph
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import (
    CheckpointPersistence,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.prompts import bundled_artifact_stages_prompt
from datamodel_workflow.runtime.generation import WorkflowExecutor
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.threads.queue import queued_work, now_utc
from datamodel_workflow.threads.repository import ThreadConflict
from datamodel_workflow.threads.worker import ExecutionContext
from tests.support.modelling import SOURCE, artifact_response, modelling_inputs
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def gated_recipe(*, terminal: bool = False) -> str:
    recipe = yaml.safe_load(bundled_artifact_stages_prompt())
    tbox, abox = recipe["stages"][:2]
    tbox["review_after"] = True
    if terminal:
        recipe["stages"] = [tbox]
    else:
        abox["inputs"] = {"tbox": "tbox"}
        abox["messages"][-1]["template"] += "\nBound TBox: {input.tbox}"
        recipe["stages"] = [tbox, abox]
    return yaml.safe_dump(recipe, sort_keys=False, allow_unicode=True)


def run_body(thread_id: str, revision: int) -> dict[str, object]:
    return {
        "expected_revision": revision,
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
    }


def decision_body(
    thread: dict,
    *,
    decision: str = "continue",
    reason: str | None = None,
    operation_id: str = "stage-decision",
) -> dict[str, object]:
    gate = thread["pending_stage_review"]
    return {
        "expected_revision": thread["revision"],
        "operation_id": operation_id,
        **gate,
        "decision": decision,
        "reason": reason,
    }


async def test_gate_resumes_exact_prefix_after_restart_without_provider_replay(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread_id = "gated-two-stage"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = gated_recipe()
    state["pause_return_delay"] = 0.05  # Let the watcher observe the committed pause.
    state["fixtures"].append([completion_response(artifact_response("tbox"))])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    paused = (await client.get(f"/api/threads/{thread_id}")).json()
    assert paused["status"] == "needs_review"
    assert paused["current_draft"] is None
    gate = paused["pending_stage_review"]
    assert gate["stage_id"] == "tbox"
    assert gate["attempt_id"] == paused["current_attempt_id"]
    checkpoint = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": gate["checkpoint_item_id"],
            "type": "stage_checkpoint",
        }
    )
    assert set(checkpoint["body"]) == {
        "run_id",
        "ordinal",
        "input_sha256",
        "prompt_sha256",
        "checkpoint_sha256",
        "checkpoint",
    }
    checkpoint = (await service.repository.decode_item(checkpoint)).model_dump(
        mode="json"
    )
    assert checkpoint["body"]["checkpoint_sha256"] == gate["checkpoint_sha256"]
    assert checkpoint["body"]["input_sha256"]
    assert checkpoint["body"]["prompt_sha256"]
    assert checkpoint["body"]["prompt_source_sha256"]
    assert checkpoint["body"]["rendered_messages_sha256"]
    assert checkpoint["body"]["bound_inputs_sha256"]
    assert checkpoint["body"]["calls_used"] == 1
    stage = checkpoint["body"]["stage"]
    assert stage["proposal_kind"] == "tbox" and stage["proposal"]
    gate_view = await client.get(f"/api/threads/{thread_id}/stage-review")
    assert gate_view.status_code == 200, gate_view.text
    assert gate_view.json()["gate"] == gate
    checkpoint_view = deepcopy(checkpoint["body"])
    for message in checkpoint_view["stage"]["transcript"]:
        message.pop("provider_state", None)
    assert gate_view.json()["stage_leaves"] == [checkpoint_view]
    assert gate_view.json()["bound_inputs"] == []
    retry = await client.post(
        f"/api/threads/{thread_id}/retry",
        json={
            "expected_revision": paused["revision"],
        },
    )
    assert retry.status_code == 409
    another = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            paused["revision"],
        ),
    )
    assert another.status_code == 409
    scope = ThreadScope(project_id="rg", owner_id="alice")
    frozen = await service.repository.prepared_for(
        await service.repository.get(thread_id, scope)
    )
    with pytest.raises(ThreadConflict):
        await service.repository.add_attempt(
            thread_id,
            scope,
            make_attempt(frozen, (f"{thread_id}:initial",)),
            paused["revision"],
            work=queued_work(
                frozen,
                service.policy,
                now_utc(),
            ),
        )
    with pytest.raises(ThreadConflict):
        await service.repository.transition(
            thread_id, scope, "queued", paused["revision"]
        )
    foreign = await client.post(
        f"/api/threads/{thread_id}/stage-review",
        json=decision_body(paused),
        headers={"x-test-owner": "bob"},
    )
    assert foreign.status_code == 404
    stale = await client.post(
        f"/api/threads/{thread_id}/stage-review",
        json={
            **decision_body(paused),
            "checkpoint_sha256": "0" * 64,
        },
    )
    assert stale.status_code == 409
    stale_revision = await client.post(
        f"/api/threads/{thread_id}/stage-review",
        json={
            **decision_body(paused),
            "expected_revision": paused["revision"] - 1,
        },
    )
    assert stale_revision.status_code == 409
    approved = await client.post(
        f"/api/threads/{thread_id}/stage-review", json=decision_body(paused)
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "queued"
    assert approved.json()["current_attempt_id"] == gate["attempt_id"]
    assert approved.json()["pending_stage_review"] is None
    replay = await client.post(
        f"/api/threads/{thread_id}/stage-review", json=decision_body(paused)
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["revision"] == approved.json()["revision"]
    collision = await client.post(
        f"/api/threads/{thread_id}/stage-review",
        json={
            **decision_body(paused),
            "decision": "changes_requested",
            "reason": "Change the TBox.",
        },
    )
    assert collision.status_code == 409
    receipt = await database.thread_items.find_one(
        {"thread_id": thread_id, "type": "stage_review"}
    )
    assert receipt["body"]["request"] == {
        key: value
        for key, value in decision_body(paused).items()
        if key != "operation_id"
    }
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": thread_id,
                "type": "model_review",
            }
        )
        == 0
    )
    state["fixtures"].append([completion_response(artifact_response("abox"))])
    await run_model_worker(service, state)
    finished = (await client.get(f"/api/threads/{thread_id}")).json()
    assert finished["current_attempt_id"] == gate["attempt_id"]
    assert finished["status"] == "needs_review" and finished["current_draft"]
    final_draft = await database.thread_items.find_one(
        {
            "thread_id": thread_id,
            "item_id": finished["current_draft"]["item_id"],
        }
    )
    stages = (
        await service.repository.decode_item(final_draft)
    ).body.content.model_dump(mode="json", exclude_unset=True)["stages"]
    assert [item["stage_id"] for item in stages] == ["tbox", "abox"]
    assert stages[0] == stage
    assert len(state["calls"]) == 2
    assert [len(requests) for requests in state["calls"]] == [1, 1]
    provenance = await client.get(
        f"/api/threads/{thread_id}/drafts/{finished['current_draft']['item_id']}"
        "/provenance?revision=1"
    )
    assert provenance.status_code == 200, provenance.text
    graph = Graph().parse(data=provenance.json()["content"], format="nt")
    checkpoint_entity = next(
        entity
        for entity in graph.subjects(RDF.type, PROV.Entity)
        if any(
            gate["checkpoint_sha256"] in str(label)
            for label in graph.objects(entity, DCTERMS.identifier)
        )
    )
    assert (checkpoint_entity, PROV.wasDerivedFrom, None) in graph
    review_entity = next(
        entity
        for entity in graph.subjects(RDF.type, PROV.Entity)
        if any(
            str(label) == receipt["item_id"]
            for label in graph.objects(entity, DCTERMS.identifier)
        )
    )
    review_activity = next(graph.objects(review_entity, PROV.wasGeneratedBy))
    assert (review_activity, PROV.used, checkpoint_entity) in graph
    assert any(
        (actor, RDF.type, PROV.Person) in graph
        for actor in graph.objects(review_activity, PROV.wasAssociatedWith)
    )
    assert len(state["calls"]) == 2


async def test_terminal_gate_requires_a_separate_final_draft_review(model_http) -> None:
    client, service, database, state = model_http
    thread_id = "terminal-gate"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = gated_recipe(terminal=True)
    state["fixtures"].append([completion_response(artifact_response("tbox"))])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    paused = (await client.get(f"/api/threads/{thread_id}")).json()
    assert paused["current_draft"] is None
    continued = await client.post(
        f"/api/threads/{thread_id}/stage-review", json=decision_body(paused)
    )
    assert continued.status_code == 200, continued.text
    state["fixtures"].append([])
    await run_model_worker(service, state)
    final = (await client.get(f"/api/threads/{thread_id}")).json()
    assert final["status"] == "needs_review" and final["current_draft"]
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": thread_id,
                "type": "artifact_review",
            }
        )
        == 0
    )
    assert [len(requests) for requests in state["calls"]] == [1, 0]


async def test_pending_checkpoint_reservation_survives_worker_restart(
    model_http,
    monkeypatch,
) -> None:
    client, service, database, state = model_http
    thread_id = "gate-pending-reservation"
    thread = await start_model_thread(client, thread_id)
    state["prompt_yaml"] = gated_recipe()
    state["fixtures"].append([completion_response(artifact_response("tbox"))])
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json=run_body(
            thread_id,
            thread["revision"],
        ),
    )
    assert queued.status_code == 202, queued.text
    recover = service.repository.recover_item
    interrupted = False

    async def crash_after_reservation(selected_thread_id, scope):
        nonlocal interrupted
        stored = await service.repository.get(selected_thread_id, scope)
        if (
            not interrupted
            and stored.pending_item
            and stored.pending_item.type == "stage_checkpoint"
        ):
            interrupted = True
            raise RuntimeError("worker stopped after checkpoint reservation")
        await recover(selected_thread_id, scope)

    monkeypatch.setattr(service.repository, "recover_item", crash_after_reservation)
    await run_model_worker(service, state)
    assert interrupted
    stored = await database.threads.find_one({"_id": thread_id})
    assert stored["status"] == "needs_review"
    assert stored["pending_item"]["type"] == "stage_checkpoint"
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": thread_id,
                "item_id": stored["pending_stage_review"]["checkpoint_item_id"],
            }
        )
        is None
    )
    monkeypatch.setattr(service.repository, "recover_item", recover)
    pending = await client.get(f"/api/threads/{thread_id}/stage-review")
    assert pending.status_code == 200, pending.text
    assert len(pending.json()["stage_leaves"]) == 1
    stored = await database.threads.find_one({"_id": thread_id})
    assert stored["pending_item"] is None
    assert (
        await database.thread_items.find_one(
            {
                "thread_id": thread_id,
                "item_id": stored["pending_stage_review"]["checkpoint_item_id"],
            }
        )
        is not None
    )


async def test_changes_requested_and_cancellation_never_resume_provider(
    model_http,
) -> None:
    client, service, database, state = model_http
    for decision in ("changes_requested", "cancel"):
        thread_id = f"gate-{decision}"
        thread = await start_model_thread(client, thread_id)
        state["prompt_yaml"] = gated_recipe()
        state["fixtures"].append([completion_response(artifact_response("tbox"))])
        queued = await client.post(
            f"/api/threads/{thread_id}/model",
            json=run_body(
                thread_id,
                thread["revision"],
            ),
        )
        assert queued.status_code == 202, queued.text
        await run_model_worker(service, state)
        paused = (await client.get(f"/api/threads/{thread_id}")).json()
        if decision == "changes_requested":
            missing_reason = await client.post(
                f"/api/threads/{thread_id}/stage-review",
                json=decision_body(paused, decision=decision),
            )
            assert missing_reason.status_code == 422
            assert (
                missing_reason.json()["detail"]["code"]
                == "thread.stage_review.reason_required"
            )
            result = await client.post(
                f"/api/threads/{thread_id}/stage-review",
                json={
                    **decision_body(
                        paused, decision=decision, reason="Revise the TBox."
                    ),
                    "operation_id": "request-stage-changes",
                },
            )
            assert result.status_code == 200, result.text
            assert result.json()["status"] == "needs_input"
        else:
            result = await client.post(
                f"/api/threads/{thread_id}/cancel",
                json={
                    "expected_revision": paused["revision"],
                },
            )
            assert result.status_code == 200, result.text
            assert result.json()["pending_stage_review"] is None
            stale = await client.post(
                f"/api/threads/{thread_id}/stage-review", json=decision_body(paused)
            )
            assert stale.status_code == 409
        assert (
            await database.thread_items.count_documents(
                {
                    "thread_id": thread_id,
                    "type": "draft",
                }
            )
            == 0
        )
    assert [len(requests) for requests in state["calls"]] == [1, 1]


async def test_terminal_resume_finalizes_offline_without_provider_credentials() -> None:
    prepared = prepare_modelling(
        modelling_inputs(
            execution=modelling_execution(
                selection=CompletionSelection(provider="openai", model="test-model")
            )
        ),
        prompt_yaml=gated_recipe(terminal=True),
        source=SOURCE,
    )
    leaves = []

    async def checkpoint(leaf, pause_after):
        assert pause_after
        leaves.append(leaf)

    async with CompletionService(
        MockAdapter(
            [
                completion_response(artifact_response("tbox")),
            ]
        )
    ) as completion:
        first = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            checkpoint=CheckpointPersistence(
                run_id="offline-attempt", on_checkpoint=checkpoint
            ),
            bounded_executor=run_bounded,
        )
    assert first.status == "paused" and len(leaves) == 1
    executor = WorkflowExecutor(1, connections=None)
    outcome = await executor(
        prepared,
        ExecutionContext(
            owner_id="alice",
            thread_id="offline-thread",
            attempt_id="offline-attempt",
            claim_token="claim",
            resume=tuple(leaves),
            on_checkpoint=checkpoint,
            project_id="rg",
        ),
    )
    assert isinstance(outcome, tuple)
    content, valid = outcome
    assert valid and content["kind"] == "tbox"
    assert len(content["stages"]) == 1
