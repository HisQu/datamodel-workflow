"""`PasswordHasher` on Argon2id (argon2-cffi), with parameters from configuration."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final, final

from argon2 import PasswordHasher as Argon2Hasher
from argon2 import Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from dmw.accounts.domain.credentials import PasswordHash
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.accounts.domain.credentials import Password
    from dmw.kernel.config import PasswordHashingSettings

_HASH_LENGTH_BYTES: Final = 32
_SALT_LENGTH_BYTES: Final = 16
"""RFC 9106 §4: a 128-bit salt and a 256-bit tag."""


@final
class Argon2PasswordHasher:
    """Hashing takes tens of milliseconds of CPU, so it runs in a worker thread and never
    blocks the event loop. At most `maximum_concurrent_verifications` run at once, so a
    burst of logins cannot claim memory_cost each without bound. A cancelled caller keeps
    its permit until its worker thread ends, since the thread cannot be stopped."""

    __slots__ = ("_hasher", "_slots")

    def __init__(self, settings: PasswordHashingSettings) -> None:
        self._slots = asyncio.Semaphore(settings.maximum_concurrent_verifications)
        self._hasher = Argon2Hasher(
            time_cost=settings.time_cost,
            memory_cost=settings.memory_cost_kibibytes,
            parallelism=settings.parallelism,
            hash_len=_HASH_LENGTH_BYTES,
            salt_len=_SALT_LENGTH_BYTES,
            type=Type.ID,
        )

    async def hash(self, password: Password) -> PasswordHash:
        async with self._slots:
            encoded = await finish_despite_cancellation(
                asyncio.to_thread(self._hasher.hash, password.plaintext)
            )
        return PasswordHash(encoded)

    async def verify(self, password_hash: PasswordHash, password: Password) -> bool:
        try:
            async with self._slots:
                return await finish_despite_cancellation(
                    asyncio.to_thread(
                        self._hasher.verify, password_hash.encoded, password.plaintext
                    )
                )
        except VerifyMismatchError:
            return False
        except InvalidHashError as error:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A stored password hash is malformed.",
                cause=error,
            ) from error
        except VerificationError:
            # argon2-cffi raises this for a hash that decodes but fails for another reason.
            return False

    def needs_rehash(self, password_hash: PasswordHash) -> bool:
        try:
            return self._hasher.check_needs_rehash(password_hash.encoded)
        except InvalidHashError as error:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A stored password hash is malformed.",
                cause=error,
            ) from error
