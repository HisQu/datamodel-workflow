"""`SignatureVerifier` over the `cryptography` library's Ed25519 (RFC 8032)."""

from __future__ import annotations

from typing import final

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


@final
class Ed25519SignatureVerifier:
    __slots__ = ()

    def is_valid_public_key(self, public_key: bytes) -> bool:
        try:
            Ed25519PublicKey.from_public_bytes(public_key)
        except ValueError:
            return False
        return True

    def verify(self, *, public_key: bytes, message: bytes, signature: bytes) -> bool:
        try:
            Ed25519PublicKey.from_public_bytes(public_key).verify(signature, message)
        except (InvalidSignature, ValueError):
            return False
        return True
