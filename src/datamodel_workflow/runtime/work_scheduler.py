"""One bounded worker loop for independently durable work sources."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from datamodel_workflow.core.errors import IntegrityViolation
import contextlib


@dataclass(frozen=True)
class WorkSource:
    name: str
    claim: Callable[[], Awaitable[Coroutine[Any, Any, None] | None]]
    max_active: int


class WorkScheduler:
    def __init__(
        self, sources: tuple[WorkSource, ...], *, concurrency: int, poll_seconds: float
    ) -> None:
        if not sources or concurrency < 1 or poll_seconds <= 0:
            raise IntegrityViolation(
                "worker scheduler requires sources and positive bounds"
            )
        if any(source.max_active < 1 for source in sources):
            raise IntegrityViolation("work source concurrency must be positive")
        self.sources = sources
        self.concurrency = concurrency
        self.poll_seconds = poll_seconds

    async def _claim_next_available(
        self,
        active: dict[asyncio.Task[None], int],
        start: int,
    ) -> tuple[int, Coroutine[Any, Any, None]] | None:
        for offset in range(len(self.sources)):
            index = (start + offset) % len(self.sources)
            source = self.sources[index]
            if (
                sum(current == index for current in active.values())
                >= source.max_active
            ):
                continue
            work = await source.claim()
            if work is not None:
                return index, work
        return None

    async def run(self, *, stop: asyncio.Event, until_idle: bool = False) -> None:
        active: dict[asyncio.Task[None], int] = {}
        next_source = 0
        try:
            while not stop.is_set():
                while len(active) < self.concurrency and not stop.is_set():
                    claimed = await self._claim_next_available(active, next_source)
                    if claimed is None:
                        break
                    index, work = claimed
                    active[asyncio.create_task(work, name=self.sources[index].name)] = (
                        index
                    )
                    next_source = (index + 1) % len(self.sources)
                if active:
                    done, _ = await asyncio.wait(
                        active,
                        timeout=self.poll_seconds,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    for task in done:
                        active.pop(task)
                        task.result()
                elif until_idle:
                    return
                else:
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(stop.wait(), self.poll_seconds)
        finally:
            for task in active:
                task.cancel()
            await asyncio.gather(*active, return_exceptions=True)
