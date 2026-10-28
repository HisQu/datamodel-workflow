"""Counts of recent events per key in a sliding window, in this process's memory.

The limits on mail, account suggestions and MCP tool calls count with it. The number of
keys is bounded: beyond it the least recently counted keys are dropped, so memory stays
bounded at a fixed cost per event (security review L-10).
"""

from __future__ import annotations

from collections import OrderedDict, deque
from typing import TYPE_CHECKING, Final, final

if TYPE_CHECKING:
    from datetime import datetime, timedelta

MAXIMUM_TRACKED_KEYS: Final = 10_000


@final
class SlidingWindows:
    __slots__ = ("_maximum_keys", "_times", "_window")

    def __init__(self, window: timedelta, *, maximum_keys: int = MAXIMUM_TRACKED_KEYS) -> None:
        self._window = window
        self._maximum_keys = maximum_keys
        self._times: Final[OrderedDict[str, deque[datetime]]] = OrderedDict()

    def recent(self, key: str, now: datetime) -> int:
        """The events of `key` in the window ending at `now`; one a full window old is out."""
        times = self._times.get(key)
        if times is None:
            return 0
        while times and times[0] <= now - self._window:
            times.popleft()
        return len(times)

    def count(self, key: str, now: datetime) -> None:
        self._times.setdefault(key, deque()).append(now)
        self._times.move_to_end(key)
        while len(self._times) > self._maximum_keys:
            self._times.popitem(last=False)
