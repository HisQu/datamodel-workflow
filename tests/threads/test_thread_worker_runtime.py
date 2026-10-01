"""Worker cancellation and model retry policy without an external database."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from gta.completion.errors import RateLimitedError

from datamodel_workflow.connections.models import (
    ConnectionKeyUnavailable,
    ConnectionUnavailable,
)
from datamodel_workflow.connections.usage import UsageLimitExceeded
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.runners.dispatch import RemoteOutcomeUnknown, RunnerNotReady
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.queue import queued_work, now_utc
from datamodel_workflow.threads.records import CheckpointHead, ThreadRecord
from tests.support.threads import thread_record
from tests.support.annotation import prepared_annotation
from datamodel_workflow.threads.prepared import PreparedWork
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from tests.support.modelling import modelling_inputs, SOURCE
from datamodel_workflow.threads.worker import ExecutionContext, ThreadWorker


class Repository:
    def __init__(self) -> None:
        self.status = "running"
        self.fail_reads = False

    async def prepared_for(self, thread: ThreadRecord) -> PreparedWork:
        assert thread.thread_id == "t1"
        if thread.task == "datamodel":
            return prepare_modelling(
                modelling_inputs(),
                prompt_yaml=bundled_modelling_prompt(),
                source=SOURCE,
            )
        return prepared_annotation()

    async def get(self, thread_id: str, scope: object) -> ThreadRecord:
        assert thread_id == "t1"
        if self.fail_reads:
            raise RuntimeError("storage unavailable")
        return _claim().model_copy(update={"status": self.status})


class Queue:
    def __init__(self) -> None:
        self.repository = Repository()
        self.outcomes: list[str] = []

    async def checkpoints(
        self, thread_id: str, scope: object, attempt_id: str
    ) -> tuple[()]:
        assert (thread_id, attempt_id) == ("t1", "a1")
        return ()

    async def finish(
        self, claimed: ThreadRecord, content: dict[str, Any], *, valid: bool
    ) -> bool:
        self.outcomes.append("finish")
        return True

    async def fail(self, claimed: ThreadRecord, reason: str) -> bool:
        self.outcomes.append("fail:" + reason)
        return True

    async def needs_input(self, claimed: ThreadRecord, reason: str) -> bool:
        self.outcomes.append("needs_input:" + reason)
        return True

    async def defer(
        self, claimed: ThreadRecord, *, policy: WorkerPolicy, retry_after: float | None
    ) -> bool:
        self.outcomes.append("defer")
        return True


def _claim(kind: str | None = None) -> ThreadRecord:
    work = queued_work(prepared_annotation(), WorkerPolicy(), now_utc())
    work.pop("prepared")
    work["attempt_item_id"] = "a1"
    work["token"] = "claim-1"
    return thread_record(
        thread_id="t1",
        project_id="rg",
        owner_id="operator",
        status="running",
        current_attempt_id="a1",
        work=work,
        task=kind or "annotation",
        documents=(prepared_annotation().document,),
    )


@pytest.mark.asyncio
async def test_unavailable_owner_connection_needs_input_without_retry() -> None:
    queue = Queue()
    owners: list[str] = []

    async def execute(
        _payload: PreparedWork, context: ExecutionContext
    ) -> tuple[dict[str, Any], bool]:
        owners.append(context.owner_id)
        raise ConnectionUnavailable(
            "connection_unavailable", code="connection.unavailable"
        )

    worker = ThreadWorker(queue, execute, policy=WorkerPolicy())
    await worker._execute(_claim("datamodel"))
    assert owners == ["operator"]
    assert queue.outcomes == ["needs_input:connection_unavailable"]


@pytest.mark.asyncio
async def test_revoked_corpus_access_needs_input_without_retry() -> None:
    queue = Queue()
    calls = 0

    async def execute(
        _payload: PreparedWork, _context: ExecutionContext
    ) -> tuple[dict[str, Any], bool]:
        nonlocal calls
        calls += 1
        raise CorpusReadAccessDenied("corpus read access denied")

    await ThreadWorker(queue, execute, policy=WorkerPolicy())._execute(
        _claim("datamodel")
    )
    assert calls == 1
    assert queue.outcomes == ["needs_input:corpus_read_access_denied"]


@pytest.mark.asyncio
async def test_connection_usage_limit_freezes_claim_without_retry() -> None:
    queue = Queue()
    calls = 0

    async def execute(
        _payload: PreparedWork, _owner_id: str
    ) -> tuple[dict[str, Any], bool]:
        nonlocal calls
        calls += 1
        raise UsageLimitExceeded(
            "connection_usage_limit_exceeded", code="usage.limit.calls"
        )

    await ThreadWorker(queue, execute, policy=WorkerPolicy())._execute(
        _claim("datamodel")
    )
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
    failure: Exception,
    outcome: str,
) -> None:
    queue = Queue()
    calls = 0

    async def execute(
        _payload: PreparedWork, context: ExecutionContext
    ) -> tuple[dict[str, Any], bool]:
        nonlocal calls
        calls += 1
        assert (
            context.owner_id,
            context.thread_id,
            context.attempt_id,
            context.claim_token,
        ) == (
            "operator",
            "t1",
            "a1",
            "claim-1",
        )
        raise failure

    await ThreadWorker(queue, execute, policy=WorkerPolicy())._execute(
        _claim("datamodel")
    )
    assert calls == 1 and queue.outcomes == [outcome]


@pytest.mark.asyncio
async def test_missing_deployment_key_fails_with_stable_operator_reason() -> None:
    queue = Queue()

    async def execute(
        _payload: PreparedWork, _owner_id: str
    ) -> tuple[dict[str, Any], bool]:
        raise ConnectionKeyUnavailable("private keyring detail")

    worker = ThreadWorker(queue, execute, policy=WorkerPolicy())
    await worker._execute(_claim("datamodel"))
    assert queue.outcomes == ["fail:connection_key_unavailable"]


@pytest.mark.asyncio
async def test_owner_cancel_interrupts_pending_execution() -> None:
    queue = Queue()
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def execute(
        payload: PreparedWork, _owner_id: str
    ) -> tuple[dict[str, Any], bool]:
        started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            cancelled.set()
            raise

    worker = ThreadWorker(
        queue,
        execute,
        policy=WorkerPolicy(poll_seconds=0.01, run_timeout_seconds=1),
    )
    task = asyncio.create_task(worker._execute(_claim("datamodel")))
    await asyncio.wait_for(started.wait(), 1)
    queue.repository.status = "cancelled"
    await asyncio.wait_for(task, 1)
    assert cancelled.is_set()
    assert queue.outcomes == []


@pytest.mark.asyncio
async def test_lost_claim_monitor_stops_pending_execution(caplog) -> None:
    queue = Queue()
    queue.repository.fail_reads = True

    async def execute(
        payload: PreparedWork, _owner_id: str
    ) -> tuple[dict[str, Any], bool]:
        await asyncio.Event().wait()
        return {}, True

    worker = ThreadWorker(
        queue,
        execute,
        policy=WorkerPolicy(poll_seconds=0.01, run_timeout_seconds=1),
    )
    await asyncio.wait_for(worker._execute(_claim("datamodel")), 1)
    assert queue.outcomes == ["fail:claim_monitor_failed"]
    _assert_diagnostic(caplog, "get", "storage unavailable")


@pytest.mark.asyncio
async def test_shutdown_cancellation_preserves_reason_and_never_requeues() -> None:
    queue = Queue()
    started = asyncio.Event()
    stopped = asyncio.Event()

    async def execute(
        payload: PreparedWork,
        context: ExecutionContext,
    ) -> tuple[dict[str, Any], bool]:
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()
        return {}, True

    worker = ThreadWorker(queue, execute, policy=WorkerPolicy(poll_seconds=0.01))
    task = asyncio.create_task(worker._execute(_claim("datamodel")))
    await asyncio.wait_for(started.wait(), 1)
    task.cancel("deployment shutdown")
    with pytest.raises(asyncio.CancelledError) as failure:
        await task
    assert failure.value.args == ("deployment shutdown",)
    assert task.cancelled()
    assert stopped.is_set()
    assert queue.outcomes == ["fail:worker_interrupted"]


@pytest.mark.asyncio
async def test_corrupted_saved_progress_fails_before_provider_dispatch(
    monkeypatch, caplog
) -> None:
    queue = Queue()
    claimed = _claim("datamodel")
    claimed = claimed.model_copy(
        update={
            "work": claimed.require_work().model_copy(
                update={
                    "checkpoint_head": CheckpointHead(
                        item_id="saved-stage",
                        checkpoint_sha256="a" * 64,
                        ordinal=0,
                    ),
                }
            )
        }
    )
    calls = 0

    async def corrupt_checkpoints(*args: object) -> tuple[()]:
        raise RuntimeError("saved chain identity differs")

    async def execute(
        payload: PreparedWork,
        context: ExecutionContext,
    ) -> tuple[dict[str, Any], bool]:
        nonlocal calls
        calls += 1
        return {}, True

    monkeypatch.setattr(queue, "checkpoints", corrupt_checkpoints)
    worker = ThreadWorker(queue, execute, policy=WorkerPolicy())
    await worker._execute(claimed)
    assert calls == 0
    assert queue.outcomes == ["fail:checkpoint_invalid"]
    _assert_diagnostic(caplog, "corrupt_checkpoints", "saved chain identity differs")


def _assert_diagnostic(caplog, function: str, secret: str) -> None:
    record = next(
        record
        for record in caplog.records
        if record.name == "datamodel_workflow.threads.worker"
    )
    assert json.loads(record.args[1]) == {"thread_id": "t1", "attempt_id": "a1"}
    diagnostic = json.loads(record.args[2])
    assert diagnostic["exceptions"][-1]["frames"][-1]["function"] == function
    assert diagnostic["exceptions"][-1]["frames"][-1]["file"].endswith(
        "test_thread_worker_runtime.py"
    )
    assert secret not in caplog.text
    assert record.exc_info is None


@pytest.mark.asyncio
async def test_unexpected_execution_failure_logs_origin_and_keeps_durable_reason(
    caplog,
) -> None:
    queue = Queue()

    async def execute(
        payload: PreparedWork, context: ExecutionContext
    ) -> tuple[dict[str, Any], bool]:
        private_local = "private provider payload"
        try:
            raise ValueError(private_local)
        except ValueError as error:
            raise RuntimeError("private provider response") from error

    await ThreadWorker(queue, execute, policy=WorkerPolicy())._execute(
        _claim("datamodel")
    )
    assert queue.outcomes == ["fail:RuntimeError"]
    _assert_diagnostic(caplog, "execute", "private provider payload")
    assert "private provider response" not in caplog.text
    record = next(
        record
        for record in caplog.records
        if record.name == "datamodel_workflow.threads.worker"
    )
    assert [item["type"] for item in json.loads(record.args[2])["exceptions"]] == [
        "RuntimeError",
        "ValueError",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "outcome"),
    [("datamodel", "fail:rate_limited_model_run"), (None, "defer")],
)
async def test_only_annotation_auto_defers_rate_limit(
    kind: str | None,
    outcome: str,
) -> None:
    queue = Queue()

    async def execute(
        payload: PreparedWork, _owner_id: str
    ) -> tuple[dict[str, Any], bool]:
        raise RateLimitedError(retry_after=2)

    worker = ThreadWorker(
        queue,
        execute,
        policy=WorkerPolicy(poll_seconds=0.01),
    )
    await worker._execute(_claim(kind))
    assert queue.outcomes == [outcome]
