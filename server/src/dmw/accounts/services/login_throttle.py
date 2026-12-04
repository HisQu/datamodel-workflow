"""Backoff on failed logins, per account email and per client address (security review M-2).

A few failures are free. After that, each failure locks its key for twice as long as the
one before, up to a ceiling; a login attempted while either key is locked is refused with
`RATE_LIMITED` before any password is checked, so guessing also costs no Argon2 work. A
successful login clears its email's count; the address keeps its count, so an attacker's
own account cannot reset it. Counts live in this process's memory, like `RequestThrottle`,
and a key is forgotten one window after its last failure. The number of keys is bounded:
the oldest are dropped first.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.values import EmailAddress
    from dmw.accounts.ports import Clock
    from dmw.accounts.services.request_throttle import ClientAddress

MAXIMUM_TRACKED_LOGIN_KEYS: Final = 10_000
_MAXIMUM_DOUBLINGS: Final = 30


@dataclass(frozen=True, slots=True)
class LoginBackoff:
    """How one kind of key backs off: free failures, then doubling locks up to a ceiling."""

    free_failures: int
    initial: timedelta
    maximum: timedelta

    def lock_after(self, failures: int) -> timedelta:
        """How long a key stays locked after its `failures`th failure in a row."""
        if failures <= self.free_failures:
            return timedelta(0)
        doublings = min(failures - self.free_failures - 1, _MAXIMUM_DOUBLINGS)
        lock: timedelta = min(self.initial * 2**doublings, self.maximum)
        return lock


@dataclass(slots=True)
class _Failures:
    count: int
    last_failure: datetime
    locked_until: datetime


@final
class LoginThrottle:
    __slots__ = ("_clock", "_keys", "_maximum_keys", "_per_address", "_per_email", "_window")

    def __init__(
        self,
        *,
        clock: Clock,
        window: timedelta,
        per_email: LoginBackoff,
        per_address: LoginBackoff,
        maximum_keys: int = MAXIMUM_TRACKED_LOGIN_KEYS,
    ) -> None:
        self._clock = clock
        self._window = window
        self._per_email = per_email
        self._per_address = per_address
        self._maximum_keys = maximum_keys
        self._keys: Final[OrderedDict[str, _Failures]] = OrderedDict()

    def admit(self, email: EmailAddress, address: ClientAddress) -> None:
        """Return if a login may be tried now; `RATE_LIMITED` with the wait otherwise."""
        self._admit_keys((_email_key(email), _address_key(address)))

    def admit_address(self, address: ClientAddress) -> None:
        """Pairing admission: count all attempts on a separate throttle instance."""
        self._admit_keys((_address_key(address),))
        self._record_failure(_address_key(address), self._per_address)

    def check_address(self, address: ClientAddress) -> None:
        """Secret lookups (join links): `RATE_LIMITED` while the address is locked. Only
        failures count (`record_address_failure`), so many people joining from one network
        through a valid link are never held up."""
        self._admit_keys((_address_key(address),))

    def record_address_failure(self, address: ClientAddress) -> None:
        self._record_failure(_address_key(address), self._per_address)

    def _admit_keys(self, keys: tuple[str, ...]) -> None:
        now = self._clock.now()
        locked_until = max(
            (
                failures.locked_until
                for key in keys
                if (failures := self._current(key, now)) is not None
            ),
            default=now,
        )
        if locked_until > now:
            wait = max(1, int((locked_until - now).total_seconds() + 0.999))
            raise DmwError(
                ErrorCode.RATE_LIMITED,
                "Too many attempts. Wait a moment and try again.",
                details={"retry_after_seconds": wait},
            )

    def record_failure(self, email: EmailAddress, address: ClientAddress) -> None:
        self._record_failure(_email_key(email), self._per_email)
        self._record_failure(_address_key(address), self._per_address)

    def _record_failure(self, key: str, backoff: LoginBackoff) -> None:
        now = self._clock.now()
        previous = self._current(key, now)
        count = (previous.count if previous is not None else 0) + 1
        self._keys[key] = _Failures(
            count=count, last_failure=now, locked_until=now + backoff.lock_after(count)
        )
        self._keys.move_to_end(key)
        while len(self._keys) > self._maximum_keys:
            self._keys.popitem(last=False)

    def record_success(self, email: EmailAddress) -> None:
        self._keys.pop(_email_key(email), None)

    def _current(self, key: str, now: datetime) -> _Failures | None:
        failures = self._keys.get(key)
        if failures is None:
            return None
        if failures.last_failure <= now - self._window and failures.locked_until <= now:
            del self._keys[key]
            return None
        return failures


def _email_key(email: EmailAddress) -> str:
    return f"email:{email.normalised}"


def _address_key(address: ClientAddress) -> str:
    return f"address:{address.text}"
