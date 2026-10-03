"""Device identity in the operating system's credential store."""

from __future__ import annotations

import json
from typing import Protocol, cast

from .client import DeviceIdentity, PendingPairing, server_origin

SERVICE = "dmw-connect/v1"


class _Backend(Protocol):
    priority: float


class _Keyring(Protocol):
    def get_keyring(self) -> _Backend: ...
    def set_password(self, service: str, account: str, password: str) -> None: ...
    def get_password(self, service: str, account: str) -> str | None: ...
    def delete_password(self, service: str, account: str) -> None: ...


def _keyring() -> _Keyring:
    try:
        import keyring as keyring_module
    except ImportError as error:
        raise RuntimeError(
            "Install the DMW Connect keyring dependency first"
        ) from error
    keyring = cast(_Keyring, keyring_module)
    if keyring.get_keyring().priority < 1:
        raise RuntimeError("An operating-system credential store is required")
    return keyring


def require_store() -> None:
    _keyring()


def save(origin: str, identity: DeviceIdentity) -> None:
    if isinstance(identity, PendingPairing):
        raise ValueError("Owner confirmation is required before storing a paired device")
    _keyring().set_password(
        SERVICE,
        server_origin(origin),
        json.dumps(
            {"device_id": identity.device_id, "credential": identity.credential}
        ),
    )


def load(origin: str) -> DeviceIdentity | None:
    stored = _keyring().get_password(SERVICE, server_origin(origin))
    if stored is None:
        return None
    payload = json.loads(stored)
    return DeviceIdentity(payload["device_id"], payload["credential"])


def forget(origin: str) -> None:
    _keyring().delete_password(SERVICE, server_origin(origin))
