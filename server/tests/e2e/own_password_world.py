"""Konrad, a member with one PC paired through the pairing routes, for the walk of changing
one's own password (walks/own-password.json; #338, PRV-174): after the change his other sessions
end, the PC is revoked, and he signs in through the form with the new password only; Ada then
disables and enables him, which ends his session, and he signs in again (PRV-179).

    python -m tests.e2e.own_password_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator, Konrad Quellenfeld
approved, and a fictional laptop he paired by approving its code. Each keeps the cast's new
password; a walk types Konrad's with "@password". Fictional people only.
"""

from __future__ import annotations

import base64
import sys
from typing import TYPE_CHECKING

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tests.e2e.sandbox_cast import ADA, KONRAD
from tests.e2e.sandbox_seed import (
    Seed,
    approved_member,
    first_administrator,
    signed_in,
    staged_over_api,
    text_at,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    konrad = approved_member(signed_in(api, ada), KONRAD)
    key = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    device: JsonValue = {
        "public_key": base64.urlsafe_b64encode(key).rstrip(b"=").decode(),
        "label": "Fictional laptop",
        "platform": {"os": "win32", "arch": "x64"},
        "connector_version": "0.1.0",
    }
    started = api.json("POST", "/connectors/device-authorizations", json_body=device)
    code = text_at(started, "user_code")
    signed_in(api, konrad).json(
        "POST", f"/connectors/device-authorizations/{code}/approve", json_body={}
    )
    return Seed({"administrator": ada, "member": konrad}, {})


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
