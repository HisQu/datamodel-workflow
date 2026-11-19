"""A bounded least-recently-used table of derived values, safe across worker threads.

Each key's value is built once at a time: a caller asking for a key while it is being built
waits for that build and gets its value, or its error. A failed build leaves nothing
behind, so the next caller builds again. Beyond `maximum` entries the least recently used
go.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from concurrent.futures import Future
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable


@final
class BoundedCache[KeyT: Hashable, ValueT]:
    __slots__ = ("_building", "_entries", "_lock", "_maximum")

    def __init__(self, maximum: int) -> None:
        self._maximum = maximum
        self._entries: OrderedDict[KeyT, ValueT] = OrderedDict()
        self._building: dict[KeyT, Future[ValueT]] = {}
        self._lock = threading.Lock()

    def get_or_build(self, key: KeyT, build: Callable[[], ValueT]) -> ValueT:
        """Blocks while another thread builds `key`: call it off the event loop unless
        `build` is instant."""
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
                return self._entries[key]
            building = self._building.get(key)
            waits = building is not None
            if building is None:
                building = self._building[key] = Future()
        if waits:
            return building.result()
        try:
            value = build()
        except BaseException as error:
            with self._lock:
                del self._building[key]
            building.set_exception(error)
            raise
        with self._lock:
            del self._building[key]
            self._entries[key] = value
            while len(self._entries) > self._maximum:
                self._entries.popitem(last=False)
        building.set_result(value)
        return value

    def get(self, key: KeyT) -> ValueT | None:
        """The value kept for `key`, now the most recently used; `None` if none is kept."""
        with self._lock:
            if key not in self._entries:
                return None
            self._entries.move_to_end(key)
            return self._entries[key]

    def put(self, key: KeyT, value: ValueT) -> None:
        """Keep `value` for `key`, built elsewhere, such as by a coroutine that
        `get_or_build` cannot wait on."""
        with self._lock:
            self._entries[key] = value
            self._entries.move_to_end(key)
            while len(self._entries) > self._maximum:
                self._entries.popitem(last=False)
