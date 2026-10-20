"""The three collections of batch runs, and creating their indexes once."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, final

from dmw.threads.batches.persistence.batches import BatchRepository
from dmw.threads.batches.persistence.chunks import BatchChunkRepository
from dmw.threads.batches.persistence.items import BatchItemRepository

if TYPE_CHECKING:
    from dmw.kernel.persistence.ports import DatabaseConnection


@final
class BatchStorage:
    __slots__ = ("_ready", "_ready_lock", "batches", "chunks", "items")

    def __init__(self, connection: DatabaseConnection) -> None:
        self.batches = BatchRepository(connection)
        self.items = BatchItemRepository(connection)
        self.chunks = BatchChunkRepository(connection)
        self._ready = False
        self._ready_lock = asyncio.Lock()

    async def ensure_ready(self) -> None:
        async with self._ready_lock:
            if self._ready:
                return
            await self.batches.ensure_indexes()
            await self.items.ensure_indexes()
            await self.chunks.ensure_indexes()
            self._ready = True
