"""The shared protocol examples carry a real signature: a test vector both ends check
(connector-protocol.md, Authentication). The fictional device key is the 32 bytes
0x00 to 0x1f; never use it for anything else."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from dmw.accounts.adapters.ed25519_signatures import Ed25519SignatureVerifier
from dmw.accounts.domain.connectors import (
    ED25519_SIGNATURE_BYTES,
    DevicePublicKey,
    connector_signing_input,
    decoded_base64url,
)
from dmw.kernel.ids import ConnectorId

EXAMPLES: Final = Path(__file__).resolve().parents[3] / "schema/connector-protocol/examples"
TEST_VECTOR_PRIVATE_KEY: Final = bytes(range(32))


def _payload(message_type: str) -> dict[str, str]:
    message = json.loads((EXAMPLES / f"{message_type}.json").read_text(encoding="utf-8"))
    payload: dict[str, str] = message["payload"]
    return payload


def test_example_auth_response_signs_the_example_challenge() -> None:
    challenge = _payload("auth.challenge")
    response = _payload("auth.response")
    public_key = Ed25519PrivateKey.from_private_bytes(TEST_VECTOR_PRIVATE_KEY).public_key()
    signed = connector_signing_input(
        server_origin=challenge["server_origin"],
        connector_id=ConnectorId.parse(response["connector_id"]),
        nonce=challenge["nonce"],
    )
    signature = decoded_base64url(
        response["signature"], field_name="signature", expected_bytes=ED25519_SIGNATURE_BYTES
    )
    verifier = Ed25519SignatureVerifier()

    assert verifier.verify(
        public_key=public_key.public_bytes_raw(), message=signed, signature=signature
    )
    assert not verifier.verify(
        public_key=public_key.public_bytes_raw(), message=signed + b"x", signature=signature
    )
    assert DevicePublicKey(public_key.public_bytes_raw()).text == (
        "A6EHv_POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg"
    )
