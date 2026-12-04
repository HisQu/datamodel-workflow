"""The mail throttle counts each subject; its memory bound is the kernel's sliding windows'."""

from __future__ import annotations

from datetime import timedelta

import pytest

from dmw.accounts import ClientAddress, EmailAddress
from dmw.accounts.services.request_throttle import RequestThrottle
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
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
