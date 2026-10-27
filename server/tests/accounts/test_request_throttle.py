"""The mail throttle's memory is bounded at a fixed cost (security review L-10)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from dmw.accounts import ClientAddress, EmailAddress
from dmw.accounts.services.request_throttle import RequestThrottle
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.support import ControlledClock


def _throttle(clock: ControlledClock, maximum_keys: int) -> RequestThrottle:
    return RequestThrottle(
        clock=clock,
        window=timedelta(minutes=15),
        per_subject=1,
        per_address=100,
        maximum_keys=maximum_keys,
    )


def test_the_limit_holds_while_its_key_is_tracked() -> None:
    throttle = _throttle(ControlledClock(), maximum_keys=10)
    ada = EmailAddress.parse("ada@example.invalid")
    throttle.admit(ada, ClientAddress("192.0.2.1"))

    with pytest.raises(DmwError) as raised:
        throttle.admit(ada, ClientAddress("192.0.2.2"))
    assert raised.value.code is ErrorCode.RATE_LIMITED


def test_beyond_the_bound_the_least_recently_counted_keys_go() -> None:
    throttle = _throttle(ControlledClock(), maximum_keys=4)
    address = ClientAddress("192.0.2.1")
    first = EmailAddress.parse("first@example.invalid")
    throttle.admit(first, address)
    for number in range(3):
        throttle.admit(EmailAddress.parse(f"other{number}@example.invalid"), address)

    throttle.admit(first, address)  # its key was dropped, so it counts from zero again
    assert len(throttle._seen) <= 4  # noqa: SLF001 - the bound is the subject
