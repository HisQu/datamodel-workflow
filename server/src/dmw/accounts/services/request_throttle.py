"""Limits on requests that send mail (registration, verification, password reset), and on
account suggestions (`member_suggestions`), each with its own instance and settings.

Per subject (the email mailed, or the account asking) and per client address, in a sliding
window, in this process's memory: DMW runs
one server process (v1's deployment rule too). A restart forgets the counts, which only
loosens the limit for one window. The web container's `limit_req` is a second layer.
A refused request reveals nothing about accounts: the limit counts every subject alike.
"""

from __future__ import annotations

from collections import OrderedDict, deque
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.ports import Clock
    from dmw.kernel.ids import UserId

MAXIMUM_TRACKED_KEYS: Final = 10_000
"""Beyond this, the least recently counted keys are dropped, so memory stays bounded at
a fixed cost per request (security review L-10)."""


@dataclass(frozen=True, slots=True)
class ClientAddress:
    """The address a request came from, as the server sees it behind trusted proxies."""

    text: str


@final
class RequestThrottle:
    __slots__ = ("_clock", "_maximum_keys", "_per_address", "_per_subject", "_seen", "_window")

    def __init__(
        self,
        *,
        clock: Clock,
        window: timedelta,
        per_subject: int,
        per_address: int,
        maximum_keys: int = MAXIMUM_TRACKED_KEYS,
    ) -> None:
        self._clock = clock
        self._window = window
        self._per_subject = per_subject
        self._per_address = per_address
        self._maximum_keys = maximum_keys
        self._seen: Final[OrderedDict[str, deque[datetime]]] = OrderedDict()

    def admit(self, subject: EmailAddress | UserId, address: ClientAddress) -> None:
        """Count one request; raise `RATE_LIMITED` if either limit is reached."""
        now = self._clock.now()
        subject_key = f"subject:{subject}"
        address_key = f"address:{address.text}"
        if (
            self._recent(subject_key, now) >= self._per_subject
            or self._recent(address_key, now) >= self._per_address
        ):
            raise DmwError(
                ErrorCode.RATE_LIMITED,
                "Too many requests. Wait a few minutes and try again.",
                details={"retry_after_seconds": int(self._window.total_seconds())},
            )
        for key in (subject_key, address_key):
            self._seen.setdefault(key, deque()).append(now)
            self._seen.move_to_end(key)
        while len(self._seen) > self._maximum_keys:
            self._seen.popitem(last=False)

    def _recent(self, key: str, now: datetime) -> int:
        times = self._seen.get(key)
        if times is None:
            return 0
        while times and times[0] <= now - self._window:
            times.popleft()
        return len(times)
