"""The two collections of memories, and creating their indexes once."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, final

from dmw.threads.memories.persistence.memories import MemoryRepository
from dmw.threads.memories.persistence.policies import MemoryPolicyRepository

if TYPE_CHECKING:
    from dmw.kernel.persistence.ports import DatabaseConnection


@final
class MemoryStorage:
    __slots__ = ("_ready", "_ready_lock", "memories", "policies")

    def __init__(self, connection: DatabaseConnection) -> None:
        self.memories = MemoryRepository(connection)
        self.policies = MemoryPolicyRepository(connection)
        self._ready = False
        self._ready_lock = asyncio.Lock()

    async def ensure_ready(self) -> None:
        async with self._ready_lock:
            if self._ready:
                return
            await self.memories.ensure_indexes()
            self._ready = True
