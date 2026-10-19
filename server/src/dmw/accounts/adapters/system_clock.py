"""`Clock` on the system time."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final


@final
class SystemClock:
    __slots__ = ()

    def now(self) -> datetime:
        current = datetime.now(UTC)
        # MongoDB stores milliseconds; truncating here keeps a written time equal to its
        # read-back value.
        return current.replace(microsecond=current.microsecond // 1000 * 1000)
