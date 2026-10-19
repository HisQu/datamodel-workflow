"""Limits on the requests that send mail (registration, verification, password reset).

Per email and per client address, in a sliding window, in this process's memory: DMW runs
one server process (v1's deployment rule too). A restart forgets the counts, which only
loosens the limit for one window. The web container's `limit_req` is a second layer.
A refused request reveals nothing about accounts: the limit counts every address alike.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.ports import Clock

MAXIMUM_TRACKED_KEYS: Final = 10_000
"""Beyond this, keys whose window has passed are dropped, so memory stays bounded."""


@dataclass(frozen=True, slots=True)
class ClientAddress:
    """The address a request came from, as the server sees it behind trusted proxies."""

    text: str


@final
class RequestThrottle:
    __slots__ = ("_clock", "_per_address", "_per_email", "_seen", "_window")

    def __init__(
        self, *, clock: Clock, window: timedelta, per_email: int, per_address: int
    ) -> None:
        self._clock = clock
        self._window = window
        self._per_email = per_email
        self._per_address = per_address
        self._seen: Final[dict[str, deque[datetime]]] = {}

    def admit(self, email: EmailAddress, address: ClientAddress) -> None:
        """Count one request; raise `RATE_LIMITED` if either limit is reached."""
        now = self._clock.now()
        email_key = f"email:{email.normalised}"
        address_key = f"address:{address.text}"
        if (
            self._recent(email_key, now) >= self._per_email
            or self._recent(address_key, now) >= self._per_address
        ):
            raise DmwError(
                ErrorCode.RATE_LIMITED,
                "Too many requests. Wait a few minutes and try again.",
                details={"retry_after_seconds": int(self._window.total_seconds())},
            )
        for key in (email_key, address_key):
            self._seen.setdefault(key, deque()).append(now)
        if len(self._seen) > MAXIMUM_TRACKED_KEYS:
            self._forget_quiet_keys(now)

    def _recent(self, key: str, now: datetime) -> int:
        times = self._seen.get(key)
        if times is None:
            return 0
        while times and times[0] <= now - self._window:
            times.popleft()
        return len(times)

    def _forget_quiet_keys(self, now: datetime) -> None:
        for key in [key for key in self._seen if self._recent(key, now) == 0]:
            del self._seen[key]
