"""A configured 200-source batch keeps bounded work, isolated failures and exact replay."""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import timedelta

import pytest
from gta.completion import CompletionResponse, Credentials, Message, Usage
from gta.completion.errors import RateLimitedError
from gta.completion.mock import MockAdapter

from datamodel_workflow.connections.usage import ConnectionUsageService
from datamodel_workflow.connections.usage_models import (
    ResourceUsagePolicy,
    UsageContext,
    UsagePolicy,
)
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runners.dispatch import RemoteOutcomeUnknown
from datamodel_workflow.runtime import generation as generation_runtime
from datamodel_workflow.runtime.generation import WorkflowExecutor
from datamodel_workflow.threads import queue as queue_module
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.worker import ThreadWorker
from tests.support.batches import request, scope

pytest_plugins = ("tests.support.mongo", "tests.support.batches")


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("batch_env", [{"max_batch_documents": 200}], indirect=True)
async def test_large_batch_finishes_without_replaying_failures_or_completed_sources(
    batch_env, monkeypatch
):
    env = batch_env
    document_ids = [f"source{number:03d}" for number in range(200)]
    body = request("cohort", document_ids)
    started = await env.client.post("/api/thread-batches", json=body)
    assert started.status_code == 202, started.text
    assert started.json()["total"] == 200
    clock = [queue_module.now_utc()]
    monkeypatch.setattr(queue_module, "now_utc", lambda: clock[0])
    policy = WorkerPolicy(concurrency=4, poll_seconds=0.01)
    executor = WorkflowExecutor(policy.concurrency)
    calls: Counter[str] = Counter()
    active = peak = 0
    first_wave = asyncio.Event()

    async def execute(prepared, context):
        nonlocal active, peak
        identifier = prepared.document.document_id
        calls[identifier] += 1
        active += 1
        peak = max(peak, active)
        if active == policy.concurrency:
            first_wave.set()
        try:
            await asyncio.wait_for(first_wave.wait(), 10)
            assert context.owner_id == "alice" and context.batch_id == "cohort"
            if identifier == "source010":
                raise RuntimeError("controlled pre-dispatch failure")
            if identifier == "source011":
                raise RemoteOutcomeUnknown("controlled ambiguous outcome")
            if identifier == "source012" and calls[identifier] == 1:
                raise RateLimitedError(retry_after=60)
            return await executor(prepared, context)
        finally:
            active -= 1

    worker = ThreadWorker(env.service.queue, execute, policy=policy)
    await worker.run(stop=asyncio.Event(), until_idle=True)
    first = (await env.client.get("/api/thread-batches/cohort")).json()
    assert peak == policy.concurrency and active == 0
    assert Counter(item["status"] for item in first["items"]) == {
        "needs_review": 197,
        "failed": 2,
        "queued": 1,
    }
    assert calls == Counter(document_ids)
    deferred = await env.repository.get("cohort_012", scope())
    assert deferred.require_work().deferrals == 1
    assert await env.service.queue.claim() is None

    clock[0] += timedelta(seconds=60)
    await worker.run(stop=asyncio.Event(), until_idle=True)
    completed = (await env.client.get("/api/thread-batches/cohort")).json()
    assert completed["finished"] == 200
    assert Counter(item["status"] for item in completed["items"]) == {
        "needs_review": 198,
        "failed": 2,
    }
    assert calls == Counter([*document_ids, "source012"])
    assert await env.repository.items.count_documents({"type": "draft"}) == 198
    assert await env.db.accepted_results.count_documents({}) == 0

    replay = await env.client.post("/api/thread-batches", json=body)
    assert replay.status_code == 202 and replay.json() == completed
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert calls == Counter([*document_ids, "source012"])
    assert env.prepared_calls == document_ids
    assert await env.repository.threads.count_documents({}) == 200
    assert (
        await env.client.get(
            "/api/thread-batches/cohort", headers={"x-test-owner": "bob"}
        )
    ).status_code == 404


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("batch_env", [{"max_batch_documents": 200}], indirect=True)
async def test_large_extraction_batch_accounts_for_every_source_under_shared_call_limit(
    batch_env, monkeypatch
):
    env = batch_env
    allowance = UsagePolicy(
        max_calls=8, max_estimated_tokens=1_000_000, max_output_tokens=4096
    )
    meter = ConnectionUsageService(
        env.db, resource_policy=ResourceUsagePolicy(batch=allowance)
    )
    await meter.ensure_indexes()
    calls = []

    class Transport(MockAdapter):
        async def complete(self, request, credentials):
            calls.append(request)
            return await super().complete(request, credentials)

    def transport():
        return Transport(
            [
                CompletionResponse(
                    message=Message(
                        role="assistant",
                        content='{"summary":"No assertions","abox":"","evidence":[]}',
                    ),
                    usage=Usage(input_tokens=10, output_tokens=5),
                )
            ]
        )

    monkeypatch.setattr(generation_runtime, "OpenAIAdapter", transport)
    document_ids = [f"source{number:03d}" for number in range(200)]
    body = {
        **request("budgeted", document_ids),
        "task": "extraction",
        "model_draft": env.draft.model_dump(mode="json"),
        "candidate_sha256": env.candidate.candidate_sha256,
        "selection": {
            "provider": "openai",
            "model": "fixture",
            "connection_id": "installation",
        },
    }
    started = await env.client.post("/api/thread-batches", json=body)
    assert started.status_code == 202, started.text
    executor = WorkflowExecutor(
        4,
        connection_usage=meter,
        project=ProjectConfig(connection_policy={"allowed_routes": ["installation"]}),
        installation_credentials={
            "openai": Credentials(api_key="synthetic-offline-key")
        },
    )
    worker = ThreadWorker(
        env.service.queue,
        executor,
        policy=WorkerPolicy(concurrency=4, poll_seconds=0.01),
    )
    await worker.run(stop=asyncio.Event(), until_idle=True)
    result = (await env.client.get("/api/thread-batches/budgeted")).json()
    assert result["finished"] == 200
    assert len(calls) == allowance.max_calls
    assert Counter(item["status"] for item in result["items"]) == {
        "needs_input": 192,
        "needs_review": 8,
    }, await env.repository.items.find(
        {"type": "draft"},
        {"_id": 0, "body.content.report": 1, "body.content.checker_report": 1},
    ).to_list()
    assert (
        await env.repository.items.count_documents({"type": "draft"})
        == allowance.max_calls
    )
    assert (
        await env.repository.items.count_documents(
            {
                "type": "status",
                "body.reason": "connection_usage_limit_exceeded",
            }
        )
        == 200 - allowance.max_calls
    )
    batch_scope = meter.resource_scopes(
        "alice",
        UsageContext(
            project_id="rg",
            thread_id="budgeted_000",
            batch_id="budgeted",
        ),
    )[-1]
    summary = await meter.resource_summary(batch_scope)
    assert (summary.reserved_calls, summary.completed_calls, summary.pending_calls) == (
        8,
        8,
        0,
    )
    assert (
        summary.reported_input_tokens,
        summary.reported_output_tokens,
        summary.guard_tokens,
    ) == (80, 40, 120)
    assert await env.db.accepted_results.count_documents({}) == 0

    assert (await env.client.post("/api/thread-batches", json=body)).json() == result
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert len(calls) == allowance.max_calls
    assert env.extraction_calls == document_ids
