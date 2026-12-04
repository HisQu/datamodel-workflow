"""Limits on requests that send mail (registration, verification, password reset), and on
account suggestions (`member_suggestions`), each with its own instance and settings.

Per subject (the email mailed, or the account asking) and per client address, in the
kernel's bounded sliding windows: DMW runs one server process (v1's deployment rule too).
A restart forgets the counts, which only loosens the limit for one window. The web
container's `limit_req` is a second layer.
A refused request reveals nothing about accounts: the limit counts every subject alike.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.sliding_windows import MAXIMUM_TRACKED_KEYS, SlidingWindows

if TYPE_CHECKING:
    from datetime import timedelta

    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.ports import Clock
    from dmw.kernel.ids import UserId


@dataclass(frozen=True, slots=True)
class ClientAddress:
    """The address a request came from, as the server sees it behind trusted proxies."""

    text: str


@final
class RequestThrottle:
    __slots__ = ("_clock", "_per_address", "_per_subject", "_window", "_windows")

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
        self._windows = SlidingWindows(window, maximum_keys=maximum_keys)

    def admit(self, subject: EmailAddress | UserId, address: ClientAddress) -> None:
        """Count one request; raise `RATE_LIMITED` if either limit is reached."""
        now = self._clock.now()
        subject_key = f"subject:{subject}"
        address_key = f"address:{address.text}"
        if (
            self._windows.recent(subject_key, now) >= self._per_subject
            or self._windows.recent(address_key, now) >= self._per_address
        ):
            raise DmwError(
                ErrorCode.RATE_LIMITED,
                "Too many requests. Wait a few minutes and try again.",
                details={"retry_after_seconds": int(self._window.total_seconds())},
            )
        for key in (subject_key, address_key):
            self._windows.count(key, now)
