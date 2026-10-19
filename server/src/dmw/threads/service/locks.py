"""One asyncio lock per key, kept only while someone holds or waits for it.

Within this process, it serialises the runner per Thread, so two tasks rarely race to
decide. Correctness does not depend on it: the conditional append is what makes a
decision happen at most once, across processes too (T-7).
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Hashable


@final
class KeyedLocks:
    __slots__ = ("_locks", "_users")

    def __init__(self) -> None:
        self._locks: dict[Hashable, asyncio.Lock] = {}
        self._users: dict[Hashable, int] = {}

    @asynccontextmanager
    async def held(self, key: Hashable) -> AsyncIterator[None]:
        lock = self._locks.setdefault(key, asyncio.Lock())
        self._users[key] = self._users.get(key, 0) + 1
        try:
            async with lock:
                yield
        finally:
            self._users[key] -= 1
            if self._users[key] == 0:
                del self._users[key]
                del self._locks[key]
