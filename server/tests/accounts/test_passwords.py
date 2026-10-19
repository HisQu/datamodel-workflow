"""Password policy and Argon2id hashing, including rehash on a parameter change."""

from __future__ import annotations

import pytest

from dmw.accounts.adapters.argon2_password_hasher import Argon2PasswordHasher
from dmw.accounts.domain.credentials import Password, PasswordHash, PasswordPolicy
from dmw.kernel.config import PasswordHashingSettings
from dmw.kernel.errors import DmwError, ErrorCode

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


@pytest.mark.parametrize(
    ("plaintext", "broken_rule"),
    [
        pytest.param("x" * 11, "minimum_length", id="too short"),
        pytest.param("x" * 65, "maximum_length", id="too long"),
    ],
)
def test_policy_names_the_broken_rule_but_never_the_password(
    plaintext: str, broken_rule: str
) -> None:
    policy = PasswordPolicy(minimum_length=12, maximum_length=64)

    with pytest.raises(DmwError) as raised:
        policy.check(Password(plaintext))

    assert raised.value.code is ErrorCode.INVALID_VALUE
    assert raised.value.details == {"field": "password", "rule": broken_rule}
    assert plaintext not in str(raised.value)


def test_policy_accepts_the_bounds() -> None:
    policy = PasswordPolicy(minimum_length=12, maximum_length=64)

    policy.check(Password("x" * 12))
    policy.check(Password("x" * 64))
