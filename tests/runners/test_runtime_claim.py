"""Runner and worker share one exact durable claim verifier."""

from __future__ import annotations

import pytest

from datamodel_workflow.runners.config import RunnerPolicy
from datamodel_workflow.runtime.runners import build_runner_service
from datamodel_workflow.threads.worker import ExecutionContext

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.asyncio
@pytest.mark.integration
async def test_runner_dispatch_checks_exact_owner_attempt_and_token(disposable_mongo):
    await disposable_mongo.threads.insert_one(
        {
            "_id": "thread",
            "owner_id": "alice",
            "status": "running",
            "current_attempt_id": "attempt",
            "work": {"token": "claim"},
        }
    )
    runner = build_runner_service(disposable_mongo, policy=RunnerPolicy())
    check = runner.dispatch.claim_is_current
    assert await check(
        ExecutionContext("alice", "thread", "attempt", "claim", project_id="rg")
    )
    for context in (
        ExecutionContext("bob", "thread", "attempt", "claim", project_id="rg"),
        ExecutionContext("alice", "thread", "other", "claim", project_id="rg"),
        ExecutionContext("alice", "thread", "attempt", "other", project_id="rg"),
    ):
        assert not await check(context)
    await disposable_mongo.threads.update_one(
        {"_id": "thread"},
        {"$set": {"status": "needs_input"}},
    )
    assert not await check(
        ExecutionContext("alice", "thread", "attempt", "claim", project_id="rg")
    )
