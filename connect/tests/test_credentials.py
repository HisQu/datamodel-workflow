from __future__ import annotations

import json
import sys
from types import SimpleNamespace

import pytest
from dmw_connect.client import DeviceIdentity
from dmw_connect.credentials import SERVICE, forget, load, require_store, save


def test_device_identity_uses_credential_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    values: dict[tuple[str, str], str] = {}
    backend = SimpleNamespace(
        get_keyring=lambda: SimpleNamespace(priority=1),
        set_password=lambda service, account, secret: values.__setitem__(
            (service, account), secret
        ),
        get_password=lambda service, account: values.get((service, account)),
        delete_password=lambda service, account: values.pop((service, account)),
    )
    monkeypatch.setitem(sys.modules, "keyring", backend)
    origin = "https://example.org"
    identity = DeviceIdentity("device-one", "secret-credential")
    save(origin, identity)
    assert load(origin) == identity
    assert json.loads(values[(SERVICE, origin)])["credential"] == identity.credential
    forget(origin)
    assert load(origin) is None


def test_missing_os_credential_store_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(
        sys.modules,
        "keyring",
        SimpleNamespace(
            get_keyring=lambda: SimpleNamespace(priority=0),
        ),
    )
    with pytest.raises(RuntimeError, match="operating-system credential store"):
        require_store()
