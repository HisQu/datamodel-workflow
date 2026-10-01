"""Thread claim and execution; the shared worker owns scheduling."""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from time import monotonic
from collections.abc import Awaitable, Callable, Coroutine, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gta.completion.errors import RateLimitedError

from ..generation.modelling_checkpoint import ModellingCheckpoint
from ..diagnostics import exception_diagnostic
from ..connections.models import ConnectionKeyUnavailable, ConnectionUnavailable
from ..connections.usage import UsageLimitExceeded
from ..extraction.release import UnsupportedProvenanceMapping
from ..corpus.models import CorpusReadAccessDenied
from ..runners.dispatch import RemoteOutcomeUnknown, RunnerNotReady
from .acceptance import AcceptanceConflict, AcceptanceService
from .config import WorkerPolicy
from datamodel_workflow.core.scopes import ThreadScope
from .queue import ThreadQueue, scope_of
from ..runtime.work_scheduler import WorkScheduler, WorkSource
from .repository import MongoDocument
from .records import ThreadRecord
from .prepared import PreparedWork

logger = logging.getLogger(__name__)


def _log_failure(message: str, claimed: ThreadRecord, error: Exception) -> None:
    identity = json.dumps(
        {
            "thread_id": claimed.thread_id,
            "attempt_id": claimed.current_attempt_id,
        },
        separators=(",", ":"),
    )
    logger.warning(
        "%s: identity=%s diagnostic=%s", message, identity, exception_diagnostic(error)
    )


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    owner_id: str
    thread_id: str
    attempt_id: str
    claim_token: str
    project_id: str
    resume: tuple[ModellingCheckpoint, ...] = ()
    on_checkpoint: Callable[[ModellingCheckpoint, bool], Awaitable[None]] | None = None
    batch_id: str | None = None
    batch_work: bool = False


@dataclass(frozen=True, slots=True)
class PausedRun:
    """A committed stage gate, distinct from a terminal reviewable draft."""


Execute = Callable[
    [PreparedWork, ExecutionContext], Awaitable[tuple[MongoDocument, bool] | PausedRun]
]


def _needs_input_reason(
    error: ConnectionUnavailable
    | CorpusReadAccessDenied
    | UsageLimitExceeded
    | RunnerNotReady,
) -> str:
    """Translate dispatch prerequisites into the existing owner-actionable queue reasons."""
    if isinstance(error, ConnectionUnavailable):
        return "connection_unavailable"
    if isinstance(error, CorpusReadAccessDenied):
        return "corpus_read_access_denied"
    if isinstance(error, UsageLimitExceeded):
        return "connection_usage_limit_exceeded"
    return "runner_not_ready"


@contextmanager
def singleton_lock(path: Path) -> Iterator[None]:
    """OS-owned lock on shared worker storage; crash releases it without a lease."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0, 2)
        if not stream.tell():
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError("Another worker holds this deployment's lock") from error
        yield


class ThreadWorker:
    def __init__(
        self,
        queue: ThreadQueue,
        execute: Execute,
        *,
        policy: WorkerPolicy,
        acceptance: AcceptanceService | None = None,
    ) -> None:
        self.queue, self.execute, self.policy = queue, execute, policy
        self.acceptance = acceptance
        self._interactive = 0

    async def recover(self) -> None:
        await self.queue.ensure_indexes()
        await self.queue.recover_interrupted()
        if self.acceptance is None:
            return
        await self.acceptance.ensure_indexes()
        after = ""
        while True:
            operations = (
                await self.acceptance.operations.find(
                    {
                        "_id": {"$gt": after},
                        "state": {"$in": ["prepared", "finalizing"]},
                    }
                )
                .sort("_id", 1)
                .limit(100)
                .to_list(100)
            )
            if not operations:
                return
            for operation in operations:
                try:
                    await self.acceptance.recover(
                        operation["_id"],
                        ThreadScope(
                            project_id=operation["project_id"],
                            owner_id=operation["owner_id"],
                        ),
                    )
                except AcceptanceConflict:
                    continue
            after = operations[-1]["_id"]

    async def _execution_context(
        self,
        claimed: ThreadRecord,
    ) -> tuple[PreparedWork, ExecutionContext, float] | None:
        """Restore verified progress and freeze the active-time checkpoint callback."""
        try:
            prepared = await self.queue.repository.prepared_for(claimed)
            if claimed.task == "extraction":
                await self.queue.require_executable_release(claimed, prepared)
            resume = (
                await self.queue.checkpoints(
                    claimed.thread_id,
                    scope_of(claimed),
                    claimed.require_attempt_id(),
                )
                if (
                    claimed.task == "datamodel"
                    and claimed.require_work().checkpoint_head
                )
                else ()
            )
        except UnsupportedProvenanceMapping:
            await self.queue.fail(claimed, "provenance_mapping_requires_republish")
            return None
        except Exception as error:
            _log_failure("Checkpoint recovery failed", claimed, error)
            await self.queue.fail(claimed, "checkpoint_invalid")
            return None
        active_before = claimed.require_work().active_seconds_used
        remaining = self.policy.run_timeout_seconds - active_before
        if remaining <= 0:
            await self.queue.fail(claimed, "generation_timeout")
            return None
        started = monotonic()

        async def checkpoint(leaf: ModellingCheckpoint, pause_after: bool) -> None:
            if not await self.queue.checkpoint(
                claimed,
                leaf,
                pause_after=pause_after,
                active_seconds_used=active_before + monotonic() - started,
            ):
                raise RuntimeError("worker claim changed before checkpoint persistence")

        return (
            prepared,
            ExecutionContext(
                owner_id=claimed.owner_id,
                thread_id=claimed.thread_id,
                attempt_id=claimed.require_attempt_id(),
                claim_token=claimed.require_claim_token(),
                resume=resume,
                on_checkpoint=checkpoint,
                project_id=claimed.project_id,
                batch_id=claimed.batch_id,
                batch_work=claimed.lane == "batch",
            ),
            remaining,
        )

    async def _cancelled_execution(
        self,
        claimed: ThreadRecord,
        cancelled_by_owner: asyncio.Event,
        monitor_failed: asyncio.Event,
        error: asyncio.CancelledError,
    ) -> None:
        if cancelled_by_owner.is_set():
            return
        if monitor_failed.is_set():
            await self.queue.fail(claimed, "claim_monitor_failed")
            return
        # Cancellation/termination must never make a provider call replay automatically.
        await self.queue.fail(claimed, "worker_interrupted")
        raise error

    async def _rate_limited_execution(
        self, claimed: ThreadRecord, error: RateLimitedError
    ) -> None:
        """Defer replayable annotation work, but never rebill a staged model run."""
        if claimed.task in {"datamodel", "extraction"}:
            # Earlier stages may have spent tokens; replaying the whole run would bill twice.
            await self.queue.fail(claimed, "rate_limited_model_run")
        else:
            await self.queue.defer(
                claimed, policy=self.policy, retry_after=error.retry_after
            )

    async def _execute(self, claimed: ThreadRecord) -> None:
        prepared_context = await self._execution_context(claimed)
        if prepared_context is None:
            return
        prepared, context, remaining = prepared_context
        cancelled_by_owner = asyncio.Event()
        monitor_failed = asyncio.Event()
        execution = asyncio.ensure_future(
            self.execute(
                prepared,
                context,
            )
        )
        monitor = asyncio.create_task(
            self._watch_claim(claimed, execution, cancelled_by_owner, monitor_failed)
        )
        try:
            outcome = await asyncio.wait_for(
                execution,
                remaining,
            )
        except RateLimitedError as error:
            await self._rate_limited_execution(claimed, error)
        except (
            ConnectionUnavailable,
            CorpusReadAccessDenied,
            UsageLimitExceeded,
            RunnerNotReady,
        ) as error:
            await self.queue.needs_input(claimed, _needs_input_reason(error))
        except RemoteOutcomeUnknown:
            await self.queue.fail(claimed, "remote_outcome_unknown")
        except ConnectionKeyUnavailable:
            await self.queue.fail(claimed, "connection_key_unavailable")
        except asyncio.CancelledError as error:
            await self._cancelled_execution(
                claimed, cancelled_by_owner, monitor_failed, error
            )
        except TimeoutError:
            await self.queue.fail(claimed, "generation_timeout")
        except Exception as error:
            # Provider text may contain secrets or document content; persist only error type.
            _log_failure("Generation failed", claimed, error)
            await self.queue.fail(claimed, type(error).__name__)
        else:
            if not isinstance(outcome, PausedRun):
                content, valid = outcome
                await self.queue.finish(claimed, content, valid=valid)
        finally:
            monitor.cancel()
            await asyncio.gather(monitor, return_exceptions=True)

    async def _watch_claim(
        self,
        claimed: ThreadRecord,
        execution: asyncio.Future[tuple[MongoDocument, bool] | PausedRun],
        cancelled_by_owner: asyncio.Event,
        monitor_failed: asyncio.Event,
    ) -> None:
        """Stop pending provider awaits promptly after an owner cancels a claim."""
        while not execution.done():
            await asyncio.sleep(self.policy.poll_seconds)
            try:
                current = await self.queue.repository.get(
                    claimed.thread_id, scope_of(claimed)
                )
            except Exception as error:
                _log_failure("Claim monitor failed", claimed, error)
                monitor_failed.set()
                execution.cancel()
                return
            if (
                current.status != "running"
                or current.current_attempt_id != claimed.current_attempt_id
                or (current.work.token if current.work else None)
                != claimed.require_work().token
            ):
                if (
                    current.status == "needs_review"
                    and current.pending_stage_review is not None
                    and current.pending_stage_review.attempt_id
                    == claimed.current_attempt_id
                    and (current.work.paused_claim_token if current.work else None)
                    == claimed.require_work().token
                ):
                    return
                cancelled_by_owner.set()
                execution.cancel()
                return

    async def claim_work(self) -> Coroutine[Any, Any, None] | None:
        claimed = await self.queue.claim(
            prefer_batch=self._interactive >= self.policy.interactive_burst,
        )
        if claimed is None:
            return None
        self._interactive = (
            self._interactive + 1 if claimed.lane == "interactive" else 0
        )
        return self._execute(claimed)

    def source(self) -> WorkSource:
        return WorkSource("threads", self.claim_work, self.policy.concurrency)

    async def run(self, *, stop: asyncio.Event, until_idle: bool = False) -> None:
        await WorkScheduler(
            (self.source(),),
            concurrency=self.policy.concurrency,
            poll_seconds=self.policy.poll_seconds,
        ).run(
            stop=stop,
            until_idle=until_idle,
        )
