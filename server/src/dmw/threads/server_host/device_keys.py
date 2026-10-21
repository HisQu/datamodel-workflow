"""A server host's device key: Ed25519, as every connector has (ADR-0009).

The server host authenticates to the connector hub like any connector, by signing the
hub's challenge. Its private key is kept sealed by the vault and opened when the host
connects.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)


def _base64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


@dataclass(frozen=True, slots=True, repr=False)
class DeviceKey:
    """An Ed25519 key pair; `private` is the raw 32 bytes in base64url."""

    private: str
    public: str

    @classmethod
    def generate(cls) -> DeviceKey:
        key = Ed25519PrivateKey.generate()
        private = key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        return cls(private=_base64url(private), public=_base64url(public))

    def sign(self, message: bytes) -> str:
        """The signature in base64url without padding, as the protocol carries it."""
        raw = base64.urlsafe_b64decode(self.private + "=" * (-len(self.private) % 4))
        return _base64url(Ed25519PrivateKey.from_private_bytes(raw).sign(message))
