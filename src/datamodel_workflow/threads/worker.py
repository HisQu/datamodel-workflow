"""A bounded single-process scheduler. Generation never belongs to API lifecycle."""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import Awaitable, Callable
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from gta.completion.errors import RateLimitedError

from .acceptance import AcceptanceConflict, AcceptanceService
from .queue import ThreadQueue, WorkerPolicy, scope_of
from .repository import MongoDocument

logger = logging.getLogger(__name__)
Execute = Callable[[MongoDocument], Awaitable[tuple[MongoDocument, bool]]]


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
                    await self.acceptance.recover(operation["_id"], scope_of(operation))
                except AcceptanceConflict:
                    continue
            after = operations[-1]["_id"]

    async def _execute(self, claimed: MongoDocument) -> None:
        try:
            content, valid = await asyncio.wait_for(
                self.execute(claimed["work"]["prepared"]),
                self.policy.run_timeout_seconds,
            )
        except RateLimitedError as error:
            await self.queue.defer(
                claimed, policy=self.policy, retry_after=error.retry_after
            )
        except asyncio.CancelledError:
            # Cancellation/termination must never make a provider call replay automatically.
            await self.queue.fail(claimed, "worker_interrupted")
            raise
        except TimeoutError:
            await self.queue.fail(claimed, "generation_timeout")
        except Exception as error:
            # Provider text may contain secrets or document content; persist only error type.
            logger.warning("Generation failed: %s", type(error).__name__)
            await self.queue.fail(claimed, type(error).__name__)
        else:
            await self.queue.finish(claimed, content, valid=valid)

    async def run(self, *, stop: asyncio.Event, until_idle: bool = False) -> None:
        active: set[asyncio.Task[None]] = set()
        try:
            while not stop.is_set():
                while len(active) < self.policy.concurrency and not stop.is_set():
                    claimed = await self.queue.claim(
                        prefer_batch=self._interactive >= self.policy.interactive_burst,
                    )
                    if claimed is None:
                        break
                    self._interactive = (
                        self._interactive + 1 if claimed["lane"] == "interactive" else 0
                    )
                    active.add(asyncio.create_task(self._execute(claimed)))
                if active:
                    done, active = await asyncio.wait(
                        active,
                        timeout=self.policy.poll_seconds,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    # Storage failure stops the worker. Restart makes the remaining claims explicit failures.
                    for task in done:
                        task.result()
                elif until_idle:
                    return
                else:
                    try:
                        await asyncio.wait_for(stop.wait(), self.policy.poll_seconds)
                    except TimeoutError:
                        pass
        finally:
            for task in active:
                task.cancel()
            await asyncio.gather(*active, return_exceptions=True)
