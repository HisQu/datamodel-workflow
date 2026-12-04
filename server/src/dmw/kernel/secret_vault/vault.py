"""The key vault: secrets sealed with AES-256-GCM under a key-encryption key (PR-2).

The key-encryption key (KEK) is 32 random bytes, base64, in a file outside MongoDB; the
configuration names only its path. Its ID is the first 16 hex digits of its SHA-256, so a
sealed secret names the KEK that opens it. Previous KEK files still open what they sealed.
Each secret is bound to its record by associated data, so a ciphertext moved to another
record does not open. v1 used the same construction
(legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/connection_secrets.py).

Plain secrets exist only between `open` and their single use; nothing here logs them.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, final, override

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.config import VaultSettings

_logger: Final = logging.getLogger(__name__)
KEK_BYTES: Final = 32
NONCE_BYTES: Final = 12


@dataclass(frozen=True, slots=True)
class SealedSecret:
    """A ciphertext with what opens it; safe to store and back up."""

    kek_id: str
    nonce: bytes
    ciphertext: bytes


def _unavailable(*, message: str) -> DmwError:
    return DmwError(
        ErrorCode.DEPENDENCY_UNAVAILABLE,
        message,
        details={"setting": "vault.key_encryption_key_file"},
    )


def _kek_id(key: bytes) -> str:
    return hashlib.sha256(key).hexdigest()[:16]


def _read_kek(path: Path) -> bytes:
    try:
        key = base64.b64decode(path.read_bytes().strip(), validate=True)
    except (OSError, ValueError, binascii.Error) as error:
        raise _unavailable(message="A key-encryption key file cannot be read.") from error
    if len(key) != KEK_BYTES:
        raise _unavailable(message="A key-encryption key file does not hold 32 bytes in base64.")
    return key


@final
class KeyVault:
    """Seals with the active KEK and opens with any KEK it was given."""

    __slots__ = ("_active", "_keys")

    def __init__(self, active: bytes, previous: Sequence[bytes] = ()) -> None:
        if any(len(key) != KEK_BYTES for key in (active, *previous)):
            raise _unavailable(message="A key-encryption key must be 32 bytes.")
        self._active = _kek_id(active)
        self._keys = {_kek_id(key): key for key in (*previous, active)}

    @override
    def __repr__(self) -> str:
        return f"KeyVault(active={self._active})"

    @classmethod
    def from_files(cls, active: Path, previous: Sequence[Path] = ()) -> KeyVault:
        return cls(_read_kek(active), [_read_kek(path) for path in previous])

    @property
    def active_kek_id(self) -> str:
        return self._active

    def seal(self, secret: str, associated_data: str) -> SealedSecret:
        nonce = os.urandom(NONCE_BYTES)
        ciphertext = AESGCM(self._keys[self._active]).encrypt(
            nonce, secret.encode(), associated_data.encode()
        )
        return SealedSecret(kek_id=self._active, nonce=nonce, ciphertext=ciphertext)

    def open(self, sealed: SealedSecret, associated_data: str) -> str:
        key = self._keys.get(sealed.kek_id)
        if key is None:
            raise _unavailable(
                message="The key-encryption key that sealed this secret is not configured."
            )
        try:
            return (
                AESGCM(key).decrypt(sealed.nonce, sealed.ciphertext, associated_data.encode())
            ).decode()
        except InvalidTag as error:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR, "A sealed secret does not open for its record."
            ) from error


def generate_key_encryption_key() -> str:
    """A new KEK in its file form, for operators (`base64` of 32 random bytes)."""
    return base64.b64encode(os.urandom(KEK_BYTES)).decode()


@dataclass(frozen=True, slots=True)
class VaultOpening:
    """The installation's vault, or why it is off. One per server, shared by every module."""

    vault: KeyVault | None
    off_reason: str | None


def open_vault(settings: VaultSettings) -> VaultOpening:
    """Open the configured vault. Off, with a reason and never a key, when no KEK file is
    set or one cannot be read: every feature that seals secrets then reports itself off."""
    if not settings.key_encryption_key_file:
        return VaultOpening(None, "no key-encryption key file is configured")
    try:
        vault = KeyVault.from_files(
            Path(settings.key_encryption_key_file),
            [Path(path) for path in settings.previous_key_encryption_key_files],
        )
    except DmwError:
        _logger.warning("The secret vault is off: the key-encryption key file cannot be read")
        return VaultOpening(None, "the key-encryption key file cannot be read")
    return VaultOpening(vault, None)
