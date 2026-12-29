"""Password policy and Argon2id hashing, including rehash on a parameter change."""

from __future__ import annotations

import asyncio
import threading
from typing import TYPE_CHECKING, Literal

import pytest

from dmw.accounts.adapters import argon2_password_hasher
from dmw.accounts.adapters.argon2_password_hasher import Argon2PasswordHasher
from dmw.accounts.domain.credentials import Password, PasswordHash, PasswordPolicy
from dmw.kernel.config import PasswordHashingSettings
from dmw.kernel.errors import DmwError, ErrorCode
from tests.accounts.support import signal_acquire_attempt

if TYPE_CHECKING:
    from collections.abc import Coroutine

FAST = PasswordHashingSettings(time_cost=1, memory_cost_kibibytes=8192, parallelism=1)
STRONGER = PasswordHashingSettings(time_cost=2, memory_cost_kibibytes=8192, parallelism=1)
PASSWORD = Password("fictional password for tests")


@pytest.mark.asyncio
async def test_hash_verifies_only_its_own_password_and_hides_it() -> None:
    hasher = Argon2PasswordHasher(FAST)

    password_hash = await hasher.hash(PASSWORD)

    assert password_hash.encoded.startswith("$argon2id$")
    assert PASSWORD.plaintext not in password_hash.encoded
    assert await hasher.verify(password_hash, PASSWORD)
    assert not await hasher.verify(password_hash, Password("another fictional password"))
    assert PASSWORD.plaintext not in repr(PASSWORD)
    assert password_hash.encoded not in repr(password_hash)


@pytest.mark.asyncio
async def test_changed_parameters_ask_for_a_rehash_that_still_verifies() -> None:
    old_hash = await Argon2PasswordHasher(FAST).hash(PASSWORD)
    stronger_hasher = Argon2PasswordHasher(STRONGER)

    assert stronger_hasher.needs_rehash(old_hash)
    assert await stronger_hasher.verify(old_hash, PASSWORD), "old hashes keep working"
    new_hash = await stronger_hasher.hash(PASSWORD)
    assert not stronger_hasher.needs_rehash(new_hash)


@pytest.mark.asyncio
async def test_malformed_stored_hash_is_an_internal_error_not_a_mismatch() -> None:
    with pytest.raises(DmwError) as raised:
        await Argon2PasswordHasher(FAST).verify(PasswordHash("not-a-hash"), PASSWORD)

    assert raised.value.code is ErrorCode.INTERNAL_ERROR


class _BlockingArgon2:
    """Stands in for argon2-cffi: each call holds its worker thread until released."""

    def __init__(self) -> None:
        self.started = 0
        self.first_started = threading.Event()
        self.release = threading.Event()

    def _compute(self) -> None:
        self.started += 1
        self.first_started.set()
        self.release.wait(timeout=10)

    def hash(self, _plaintext: str) -> str:
        self._compute()
        return "$argon2id$fictional"

    def verify(self, _encoded: str, _plaintext: str) -> bool:
        self._compute()
        return True


@pytest.mark.parametrize("operation", ["hash", "verify"])
@pytest.mark.asyncio
async def test_a_cancelled_caller_holds_its_permit_until_its_worker_ends(
    operation: Literal["hash", "verify"], monkeypatch: pytest.MonkeyPatch
) -> None:
    native = _BlockingArgon2()
    monkeypatch.setattr(argon2_password_hasher, "Argon2Hasher", lambda **_: native)
    hasher = Argon2PasswordHasher(
        PasswordHashingSettings(
            time_cost=1,
            memory_cost_kibibytes=8192,
            parallelism=1,
            maximum_concurrent_verifications=1,
        )
    )

    def call() -> Coroutine[object, object, object]:
        if operation == "hash":
            return hasher.hash(PASSWORD)
        return hasher.verify(PasswordHash("$argon2id$fictional"), PASSWORD)

    first = asyncio.create_task(call())
    await asyncio.to_thread(native.first_started.wait, 10)
    first.cancel()
    attempted, acquired = signal_acquire_attempt(hasher._slots, monkeypatch)  # noqa: SLF001 - test instrumentation
    second = asyncio.create_task(call())
    # Await the second caller's attempt to acquire the occupied permit.
    await asyncio.wait_for(attempted.wait(), 10)
    assert not acquired.is_set(), "the cancelled caller retains its permit until its worker ends"
    started_while_first_ran = native.started
    native.release.set()

    assert started_while_first_ran == 1, "the second computation waits for the first worker"
    with pytest.raises(asyncio.CancelledError):
        await first
    await second
    assert native.started == 2


@pytest.mark.parametrize(
    ("plaintext", "broken_rule", "limit"),
    [
        pytest.param("x" * 11, "minimum_length", 12, id="too short"),
        pytest.param("x" * 12, None, None, id="shortest"),
        pytest.param("x" * 64, None, None, id="longest"),
        pytest.param("x" * 65, "maximum_length", 64, id="too long"),
    ],
)
def test_policy_names_the_broken_rule_and_its_limit_but_never_the_password(
    plaintext: str, broken_rule: str | None, limit: int | None
) -> None:
    policy = PasswordPolicy(minimum_length=12, maximum_length=64)
    if broken_rule is None:
        policy.check(Password(plaintext))  # the bounds themselves pass
        return

    with pytest.raises(DmwError) as raised:
        policy.check(Password(plaintext))

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details == {"field": "password", "rule": broken_rule, "limit": limit}
    assert plaintext not in str(raised.value)
