"""Backoff on failed logins, per email and per client address (security review M-2)."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

import pytest

from dmw.accounts import ClientAddress, EmailAddress
from dmw.accounts.services.login_throttle import LoginBackoff, LoginThrottle
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from tests.accounts.support import ControlledClock

BACKOFF: Final = LoginBackoff(
    free_failures=3, initial=timedelta(seconds=10), maximum=timedelta(seconds=60)
)
ADA: Final = EmailAddress.parse("ada@example.invalid")
BOB: Final = EmailAddress.parse("bob@example.invalid")
HOME: Final = ClientAddress("192.0.2.1")
ELSEWHERE: Final = ClientAddress("192.0.2.2")


def _throttle(clock: ControlledClock, **changes: object) -> LoginThrottle:
    settings: dict[str, object] = {
        "clock": clock,
        "window": timedelta(minutes=15),
        "per_email": BACKOFF,
        "per_address": LoginBackoff(
            free_failures=5, initial=timedelta(seconds=10), maximum=timedelta(seconds=60)
        ),
        **changes,
    }
    return LoginThrottle(**settings)  # type: ignore[arg-type]


def _wait(throttle: LoginThrottle, email: EmailAddress, address: ClientAddress) -> int | None:
    """The wait `admit` asks for, or None when it admits."""
    try:
        throttle.admit(email, address)
    except DmwError as error:
        refusal = error
    else:
        return None
    assert refusal.code is ErrorCode.RATE_LIMITED
    wait = refusal.details["retry_after_seconds"]
    assert isinstance(wait, int)
    return wait


def test_the_lock_doubles_after_the_free_failures_up_to_the_maximum() -> None:
    locks = [BACKOFF.lock_after(failures).total_seconds() for failures in range(1, 10)]

    assert locks == [0, 0, 0, 10, 20, 40, 60, 60, 60]


def test_an_email_backs_off_from_every_address_and_a_success_clears_it() -> None:
    clock = ControlledClock()
    throttle = _throttle(clock)
    for _ in range(4):
        throttle.admit(ADA, HOME)
        throttle.record_failure(ADA, HOME)

    assert _wait(throttle, ADA, ELSEWHERE) == 10
    assert _wait(throttle, BOB, ELSEWHERE) is None
    clock.advance(timedelta(seconds=10))
    assert _wait(throttle, ADA, HOME) is None
    throttle.record_success(ADA)
    throttle.record_failure(ADA, ELSEWHERE)
    assert _wait(throttle, ADA, ELSEWHERE) is None, "the count started again"


def test_an_address_backs_off_across_emails_and_a_success_does_not_clear_it() -> None:
    clock = ControlledClock()
    throttle = _throttle(clock)
    for number in range(6):
        throttle.record_failure(EmailAddress.parse(f"guess{number}@example.invalid"), HOME)
    throttle.record_success(ADA)

    assert _wait(throttle, ADA, HOME) == 10
    assert _wait(throttle, ADA, ELSEWHERE) is None


def test_counts_are_forgotten_a_window_after_the_last_failure() -> None:
    clock = ControlledClock()
    throttle = _throttle(clock)
    for _ in range(3):
        throttle.record_failure(ADA, HOME)
    clock.advance(timedelta(minutes=15))
    throttle.record_failure(ADA, HOME)

    assert _wait(throttle, ADA, HOME) is None


def test_the_oldest_keys_go_first_when_too_many_are_tracked() -> None:
    clock = ControlledClock()
    throttle = _throttle(clock, maximum_keys=2)
    for _ in range(4):
        throttle.record_failure(ADA, HOME)
    assert _wait(throttle, ADA, HOME) == 10
    throttle.record_failure(BOB, ELSEWHERE)

    assert _wait(throttle, ADA, HOME) is None, "ADA's and HOME's keys were dropped"


@pytest.mark.parametrize("failures", [0, 3])
def test_free_failures_never_lock(failures: int) -> None:
    clock = ControlledClock()
    throttle = _throttle(clock)
    for _ in range(failures):
        throttle.record_failure(ADA, HOME)

    assert _wait(throttle, ADA, HOME) is None


def test_secret_lookups_lock_an_address_after_its_free_failures_and_successes_never_count() -> None:
    """Join links (#192.2): only unknown secrets count, so many people joining from one network
    through a real link are never held up, and guessing backs off as failed sign-ins do."""
    clock = ControlledClock()
    throttle = _throttle(clock)
    for _ in range(50):
        throttle.check_address(HOME)
    for _ in range(5):
        throttle.check_address(HOME)
        throttle.record_address_failure(HOME)
    throttle.check_address(HOME)
    throttle.record_address_failure(HOME)

    with pytest.raises(DmwError) as refused:
        throttle.check_address(HOME)

    assert refused.value.code is ErrorCode.RATE_LIMITED
    throttle.check_address(ELSEWHERE)
    clock.advance(timedelta(seconds=10))
    throttle.check_address(HOME)
