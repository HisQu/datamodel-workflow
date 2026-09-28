"""Worker cancellation and model retry policy without an external database."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from gta.completion.errors import RateLimitedError

from src.datamodel_workflow.connections.models import ConnectionKeyUnavailable, ConnectionUnavailable
from src.datamodel_workflow.connections.usage import UsageLimitExceeded
from src.datamodel_workflow.corpus.models import CorpusReadAccessDenied
from src.datamodel_workflow.runners.dispatch import RemoteOutcomeUnknown, RunnerNotReady
from src.datamodel_workflow.threads.config import WorkerPolicy
from src.datamodel_workflow.threads.worker import ExecutionContext, ThreadWorker


class Repository:
    def __init__(self) -> None:
        self.status = "running"
        self.fail_reads = False

    async def get(self, thread_id: str, scope: object) -> dict[str, Any]:
        assert thread_id == "t1"
        if self.fail_reads:
            raise RuntimeError("storage unavailable")
        return {
            "status": self.status,
            "current_attempt_id": "a1",
            "work": {"token": "claim-1"},
        }


class Queue:
    def __init__(self) -> None:
        self.repository = Repository()
        self.outcomes: list[str] = []

    async def checkpoints(self, thread_id: str, scope: object, attempt_id: str) -> tuple[()]:
        assert (thread_id, attempt_id) == ("t1", "a1")
        return ()

    async def finish(self, claimed: dict[str, Any], content: dict[str, Any], *, valid: bool) -> bool:
        self.outcomes.append("finish")
        return True

    async def fail(self, claimed: dict[str, Any], reason: str) -> bool:
        self.outcomes.append("fail:" + reason)
        return True

    async def needs_input(self, claimed: dict[str, Any], reason: str) -> bool:
        self.outcomes.append("needs_input:" + reason)
        return True

    async def defer(self, claimed: dict[str, Any], *, policy: WorkerPolicy,
                    retry_after: float | None) -> bool:
        self.outcomes.append("defer")
        return True


def _claim(kind: str | None = None) -> dict[str, Any]:
    prepared: dict[str, str] = {"kind": kind} if kind else {}
    return {
        "_id": "t1", "project_id": "rg", "owner_id": "operator",
        "current_attempt_id": "a1", "work": {"token": "claim-1", "prepared": prepared},
    }


@pytest.mark.asyncio
async def test_unavailable_owner_connection_needs_input_without_retry() -> None:
    queue = Queue()
    owners: list[str] = []

    async def execute(_payload: dict[str, Any], context: ExecutionContext) -> tuple[dict[str, Any], bool]:
        owners.append(context.owner_id)
        raise ConnectionUnavailable("connection_unavailable")

    worker = ThreadWorker(queue, execute, policy=WorkerPolicy())
    await worker._execute(_claim("datamodel"))
    assert owners == ["operator"]
    assert queue.outcomes == ["needs_input:connection_unavailable"]


@pytest.mark.asyncio
async def test_revoked_corpus_access_needs_input_without_retry() -> None:
    queue = Queue()
    calls = 0

    async def execute(_payload: dict[str, Any], _context: ExecutionContext) -> tuple[dict[str, Any], bool]:
        nonlocal calls
        calls += 1
        raise CorpusReadAccessDenied("corpus read access denied")

    await ThreadWorker(queue, execute, policy=WorkerPolicy())._execute(_claim("datamodel"))
    assert calls == 1
    assert queue.outcomes == ["needs_input:corpus_read_access_denied"]


@pytest.mark.asyncio
async def test_connection_usage_limit_freezes_claim_without_retry() -> None:
    queue = Queue()
    calls = 0

    async def execute(_payload: dict[str, Any], _owner_id: str) -> tuple[dict[str, Any], bool]:
        nonlocal calls
        calls += 1
        raise UsageLimitExceeded("connection_usage_limit_exceeded")

    await ThreadWorker(queue, execute, policy=WorkerPolicy())._execute(_claim("datamodel"))
    assert calls == 1
    assert queue.outcomes == ["needs_input:connection_usage_limit_exceeded"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("failure", "outcome"),
    [
        (RunnerNotReady("offline"), "needs_input:runner_not_ready"),
        (RemoteOutcomeUnknown("uncertain"), "fail:remote_outcome_unknown"),
    ],
)
async def test_local_dispatch_failure_freezes_claim_without_retry(
    failure: Exception, outcome: str,
) -> None:
    queue = Queue()
    calls = 0

    async def execute(_payload: dict[str, Any], context: ExecutionContext) -> tuple[dict[str, Any], bool]:
        nonlocal calls
        calls += 1
        assert (context.owner_id, context.thread_id, context.attempt_id, context.claim_token) == (
            "operator", "t1", "a1", "claim-1",
        )
        raise failure

    await ThreadWorker(queue, execute, policy=WorkerPolicy())._execute(_claim("datamodel"))
    assert calls == 1 and queue.outcomes == [outcome]


@pytest.mark.asyncio
async def test_missing_deployment_key_fails_with_stable_operator_reason() -> None:
    queue = Queue()

    async def execute(_payload: dict[str, Any], _owner_id: str) -> tuple[dict[str, Any], bool]:
        raise ConnectionKeyUnavailable("private keyring detail")

    worker = ThreadWorker(queue, execute, policy=WorkerPolicy())
    await worker._execute(_claim("datamodel"))
    assert queue.outcomes == ["fail:connection_key_unavailable"]


@pytest.mark.asyncio
async def test_owner_cancel_interrupts_pending_execution() -> None:
    queue = Queue()
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def execute(payload: dict[str, Any], _owner_id: str) -> tuple[dict[str, Any], bool]:
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.set()
            raise

    worker = ThreadWorker(
        queue, execute,
        policy=WorkerPolicy(poll_seconds=0.01, run_timeout_seconds=1),
    )
    task = asyncio.create_task(worker._execute(_claim("datamodel")))
    await asyncio.wait_for(started.wait(), 1)
    queue.repository.status = "cancelled"
    await asyncio.wait_for(task, 1)
    assert cancelled.is_set()
    assert queue.outcomes == []


@pytest.mark.asyncio
async def test_lost_claim_monitor_stops_pending_execution() -> None:
    queue = Queue()
    queue.repository.fail_reads = True

    async def execute(payload: dict[str, Any], _owner_id: str) -> tuple[dict[str, Any], bool]:
        await asyncio.Event().wait()
        return {}, True

    worker = ThreadWorker(
        queue, execute,
        policy=WorkerPolicy(poll_seconds=0.01, run_timeout_seconds=1),
    )
    await asyncio.wait_for(worker._execute(_claim("datamodel")), 1)
    assert queue.outcomes == ["fail:claim_monitor_failed"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "outcome"),
    [("datamodel", "fail:rate_limited_model_run"), (None, "defer")],
)
async def test_only_annotation_auto_defers_rate_limit(
    kind: str | None, outcome: str,
) -> None:
    queue = Queue()

    async def execute(payload: dict[str, Any], _owner_id: str) -> tuple[dict[str, Any], bool]:
        raise RateLimitedError(retry_after=2)

    worker = ThreadWorker(
        queue, execute,
        policy=WorkerPolicy(poll_seconds=0.01),
    )
    await worker._execute(_claim(kind))
    assert queue.outcomes == [outcome]
