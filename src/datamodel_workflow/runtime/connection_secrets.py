"""Runtime-only encryption of owner-bound personal API keys."""

from __future__ import annotations

import base64
import binascii
import json
import os
from collections.abc import Mapping
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from pydantic import SecretStr

from datamodel_workflow.connections.models import ConnectionKeyUnavailable, Provider


def load_connection_keyring_secret(
    *, environ: Mapping[str, str] | None = None
) -> SecretStr | None:
    source = os.environ if environ is None else environ
    value = source.get("DMW_CONNECTION_KEYRING")
    return SecretStr(value) if value else None


class ConnectionKeyring:
    """Versioned AES-GCM keys; no encryption key is stored in Mongo."""

    def __init__(self, *, active: str, keys: dict[str, bytes]) -> None:
        if (
            not active
            or active not in keys
            or any(len(key) != 32 for key in keys.values())
        ):
            raise ConnectionKeyUnavailable("connection keyring is unavailable")
        self.active = active
        self._keys = dict(keys)

    @classmethod
    def from_environment(
        cls, *, environ: Mapping[str, str] | None = None
    ) -> ConnectionKeyring:
        secret = load_connection_keyring_secret(environ=environ)
        if secret is None:
            raise ConnectionKeyUnavailable("connection keyring is unavailable")
        try:
            parsed = json.loads(secret.get_secret_value())
            active = parsed["active"]
            encoded = parsed["keys"]
            if not isinstance(active, str) or not isinstance(encoded, dict):
                raise ValueError("invalid keyring")
            keys = {
                key_id: base64.b64decode(value, validate=True)
                for key_id, value in encoded.items()
                if isinstance(key_id, str) and isinstance(value, str)
            }
            if len(keys) != len(encoded):
                raise ValueError("invalid keyring")
            return cls(active=active, keys=keys)
        except (KeyError, TypeError, ValueError, binascii.Error) as error:
            raise ConnectionKeyUnavailable(
                "connection keyring is unavailable"
            ) from error

    @staticmethod
    def _associated_data(owner_id: str, connection_id: str, provider: str) -> bytes:
        return f"dmw-api-connection:v1:{owner_id}:{connection_id}:{provider}".encode()

    def encrypt(
        self, *, owner_id: str, connection_id: str, provider: Provider, api_key: str
    ) -> dict[str, str | int]:
        nonce = os.urandom(12)
        ciphertext = AESGCM(self._keys[self.active]).encrypt(
            nonce,
            api_key.encode(),
            self._associated_data(owner_id, connection_id, provider),
        )
        return {
            "version": 1,
            "key_id": self.active,
            "nonce": base64.b64encode(nonce).decode(),
            "ciphertext": base64.b64encode(ciphertext).decode(),
        }

    def decrypt(
        self,
        *,
        owner_id: str,
        connection_id: str,
        provider: Provider,
        sealed: dict[str, Any],
    ) -> str:
        try:
            if sealed["version"] != 1:
                raise ValueError("unsupported secret version")
            key = self._keys[sealed["key_id"]]
            nonce = base64.b64decode(sealed["nonce"], validate=True)
            ciphertext = base64.b64decode(sealed["ciphertext"], validate=True)
            return (
                AESGCM(key)
                .decrypt(
                    nonce,
                    ciphertext,
                    self._associated_data(owner_id, connection_id, provider),
                )
                .decode()
            )
        except (KeyError, TypeError, ValueError, binascii.Error, InvalidTag) as error:
            raise ConnectionKeyUnavailable(
                "connection secret cannot be decrypted"
            ) from error
