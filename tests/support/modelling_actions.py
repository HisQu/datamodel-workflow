"""Shared test actions against the modelling HTTP harness."""

from __future__ import annotations

import asyncio
import json

from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from httpx import AsyncClient

from src.datamodel_workflow.generation.modelling import (
    PreparedModellingRun,
    run_modelling,
)
from src.datamodel_workflow.generation.modelling_output import encode_modelling_result
from src.datamodel_workflow.threads.queue import WorkerPolicy
from src.datamodel_workflow.threads.service import ThreadService
from src.datamodel_workflow.threads.worker import ThreadWorker

POLICY = WorkerPolicy(poll_seconds=0.01)


async def run_model_worker(service: ThreadService, state: dict[str, object]) -> None:
    async def execute(payload: dict[str, object], _owner_id: str) -> tuple[dict[str, object], bool]:
        prepared = PreparedModellingRun.model_validate_json(json.dumps(payload))
        fixtures = state["fixtures"]
        assert isinstance(fixtures, list)
        responses = fixtures.pop(0)
        adapter = MockAdapter(responses)
        async with CompletionService(adapter) as completion:
            result = await run_modelling(prepared, service=completion)
        calls = state["calls"]
        assert isinstance(calls, list)
        calls.append(adapter.requests)
        durable = encode_modelling_result(prepared, result)
        return durable.model_dump(mode="json"), durable.report.valid

    worker = ThreadWorker(service.queue, execute, policy=POLICY)
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)


def completion_response(content: str) -> CompletionResponse:
    return CompletionResponse(message=Message(role="assistant", content=content))


async def start_model_thread(client: AsyncClient, thread_id: str) -> dict[str, object]:
    response = await client.post("/api/threads/intents", json={
        "thread_id": thread_id, "task": "datamodel", "branch": "proposal",
        "document_ids": ["s1", "s2"], "intent": "Model petitioners in both documents.",
    })
    assert response.status_code == 201, response.text
    return response.json()
