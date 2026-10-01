"""Shared test actions against the modelling HTTP harness."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import asyncio
from typing import Literal

from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from httpx import AsyncClient

from datamodel_workflow.generation.modelling import (
    CheckpointPersistence,
    PreparedModellingRun,
    run_modelling,
)
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling_output import encode_modelling_result
from datamodel_workflow.generation.prompts import parse_prompt_set
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.service import ThreadService
from datamodel_workflow.threads.prepared import PreparedWork, make_attempt
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.queue import queued_work, now_utc
from datamodel_workflow.threads.records import DraftItem
from datamodel_workflow.threads.worker import PausedRun, ThreadWorker
from tests.support.modelling import model_response, plan_response, search_output

POLICY = WorkerPolicy(poll_seconds=0.01)


async def run_model_worker(service: ThreadService, state: dict[str, object]) -> None:
    async def execute(
        prepared: PreparedWork, context
    ) -> tuple[dict[str, object], bool] | PausedRun:
        assert isinstance(prepared, PreparedModellingRun)
        fixtures = state["fixtures"]
        assert isinstance(fixtures, list)
        responses = fixtures.pop(0)
        adapter = MockAdapter(responses)
        async with CompletionService(adapter) as completion:
            has_gate = any(
                stage.review_after
                for stage in parse_prompt_set(
                    prepared.prompt_yaml,
                ).stages
            )
            result = await run_modelling(
                prepared,
                execution=ProviderExecution(completion),
                checkpoint=CheckpointPersistence(
                    run_id=context.attempt_id,
                    resume=context.resume,
                    on_checkpoint=(
                        context.on_checkpoint if has_gate or context.resume else None
                    ),
                ),
                bounded_executor=run_bounded,
            )
        calls = state["calls"]
        assert isinstance(calls, list)
        calls.append(adapter.requests)
        if result.status == "paused":
            delay = state.get("pause_return_delay", 0)
            if delay:
                await asyncio.sleep(float(delay))
            return PausedRun()
        durable = encode_modelling_result(prepared, result)
        return durable.model_dump(mode="json"), durable.report.valid

    worker = ThreadWorker(service.queue, execute, policy=POLICY)
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)


def completion_response(content: str) -> CompletionResponse:
    return CompletionResponse(message=Message(role="assistant", content=content))


async def start_model_thread(client: AsyncClient, thread_id: str) -> dict[str, object]:
    response = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": thread_id,
            "task": "datamodel",
            "branch": "proposal",
            "document_ids": ["s1", "s2"],
            "intent": "Model petitioners in both documents.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def saved_model_draft(
    client: AsyncClient,
    service: ThreadService,
    state: dict[str, object],
    thread_id: str,
) -> tuple[dict[str, object], dict[str, object]]:
    """Run one real Mode A draft and return its exact plan-stage source reference."""
    thread = await start_model_thread(client, thread_id)
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append(
        [
            completion_response(plan_response()),
            completion_response(model_response()),
        ]
    )
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            "expected_revision": thread["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": f"{thread_id}:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    current = (await client.get(f"/api/threads/{thread_id}")).json()
    items = (await client.get(f"/api/threads/{thread_id}/items")).json()
    draft = next(
        item for item in items if item["item_id"] == current["current_draft"]["item_id"]
    )
    plan = next(
        stage
        for stage in draft["body"]["content"]["stages"]
        if stage["proposal_kind"] == "plan"
    )
    source = {
        "kind": "draft",
        "item_id": draft["item_id"],
        "revision": draft["body"]["revision"],
        "stage_id": plan["stage_id"],
    }
    return current, source


async def saved_search_model_draft(
    client: AsyncClient,
    service: ThreadService,
    database,
    state: dict[str, object],
    thread_id: str,
    *,
    search_stage: Literal["plan", "model"] = "plan",
):
    """Install a genuinely executed search transcript into one saved draft audit."""
    current, source = await saved_model_draft(client, service, state, thread_id)
    prepared, output, discovered = await search_output(
        model=True, search_stage=search_stage
    )
    stored = await service.repository.store_prepared(prepared)
    thread = await service.repository.get(
        thread_id, ThreadScope(project_id="rg", owner_id="alice")
    )
    attempt = await service.repository.item_for(thread, thread.require_attempt_id())
    assert attempt.type == "attempt"
    command = make_attempt(prepared, attempt.body.intent_item_ids).model_copy(
        update={"attempt_id": attempt.item_id}
    )
    body, _ = service.repository.attempt_state(
        command, queued_work(stored, service.policy, now_utc()), stored
    )
    await database.thread_items.update_one(
        {"thread_id": thread_id, "item_id": current["current_attempt_id"]},
        {"$set": {"body": body}},
    )
    draft = await service.repository.item_for(thread, source["item_id"])
    assert draft.type == "draft"
    revised = DraftItem.model_validate(
        {
            **draft.model_dump(mode="python", by_alias=True, exclude_unset=True),
            "body": {
                **draft.body.model_dump(mode="json", exclude_unset=True),
                "content": output.model_dump(mode="json"),
            },
        }
    )
    document = await service.repository.storage.freeze(revised)
    await database.thread_items.update_one(
        {"thread_id": thread_id, "item_id": source["item_id"]},
        {"$set": {"body": document["body"]}},
    )
    return current, source, discovered
