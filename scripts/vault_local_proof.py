#!/usr/bin/env python3
"""Isolated local proof for Vault Transit envelope encryption.

This program is intentionally not imported by DMW and does not alter its
workflows. Vault Transit wraps a per-secret DEK; MongoDB stores only AES-256-GCM
ciphertext and metadata.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv
from pymongo import MongoClient


def _load_environment(path: str | None) -> None:
    if path:
        env_path = Path(path)
        if not env_path.is_file():
            raise ValueError(f"Environment file not found: {env_path}")
        load_dotenv(env_path, override=False)


def _setting(name: str, default: str) -> str:
    return os.getenv(name, default).strip()


def _is_loopback_url(url: str) -> bool:
    return urlparse(url).hostname in {"127.0.0.1", "localhost", "::1"}


def _vault_request(vault_addr: str, vault_token: str, path: str, payload: dict) -> dict:
    response = requests.post(
        f"{vault_addr.rstrip('/')}/v1/{path}",
        json=payload,
        headers={"X-Vault-Token": vault_token},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["data"]


def _configure_transit(vault_addr: str, vault_token: str, key_name: str) -> None:
    headers = {"X-Vault-Token": vault_token}
    mount = requests.get(
        f"{vault_addr.rstrip('/')}/v1/sys/mounts",
        headers=headers,
        timeout=10,
    )
    mount.raise_for_status()
    mounted_engines = mount.json().get("data", {})
    if "transit/" not in mounted_engines:
        response = requests.post(
            f"{vault_addr.rstrip('/')}/v1/sys/mounts/transit",
            json={"type": "transit"},
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()

    key = requests.get(
        f"{vault_addr.rstrip('/')}/v1/transit/keys/{key_name}",
        headers=headers,
        timeout=10,
    )
    if key.status_code == 404:
        response = requests.post(
            f"{vault_addr.rstrip('/')}/v1/transit/keys/{key_name}",
            headers=headers,
            timeout=10,
        )
        response.raise_for_status()
    elif not key.ok:
        key.raise_for_status()


def _assert_local_only(vault_addr: str, mongo_uri: str) -> None:
    if os.getenv("DMW_VAULT_PROOF_LOCAL_ONLY", "").lower() != "true":
        raise ValueError("DMW_VAULT_PROOF_LOCAL_ONLY=true is required for --exercise-encryption")
    if not _is_loopback_url(vault_addr) or not _is_loopback_url(mongo_uri):
        raise ValueError("--exercise-encryption only permits loopback Vault and MongoDB URLs")


def check_services(vault_addr: str, mongo_uri: str) -> None:
    health = requests.get(f"{vault_addr.rstrip('/')}/v1/sys/health", timeout=10)
    if health.status_code not in {200, 429, 472, 473, 501, 503}:
        health.raise_for_status()
    with MongoClient(mongo_uri, serverSelectionTimeoutMS=10_000) as client:
        client.admin.command("ping")
    print("OK: Vault and MongoDB are reachable.")


def exercise_encryption(
    vault_addr: str, vault_token: str, mongo_uri: str, database: str, key_name: str
) -> None:
    """Run and clean up a fictitious-secret round trip without printing it."""
    _assert_local_only(vault_addr, mongo_uri)
    _configure_transit(vault_addr, vault_token, key_name)
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    user_id = f"dmw-local-proof-{uuid.uuid4()}"
    provider = "fictional-provider"
    fictitious_key = "dmw-fictitious-key-not-a-real-secret"
    aad = f"user-secrets:v1:{user_id}:{provider}".encode()
    data_key = _vault_request(
        vault_addr, vault_token, f"transit/datakey/plaintext/{key_name}", {"bits": 256}
    )
    dek = base64.b64decode(data_key["plaintext"])
    nonce = os.urandom(12)
    encrypted = AESGCM(dek).encrypt(nonce, fictitious_key.encode(), aad)
    document = {
        "user_id": user_id,
        "provider": provider,
        "schema_version": 1,
        "encrypted_secret": {
            "algorithm": "AES-256-GCM",
            "nonce": base64.b64encode(nonce).decode("ascii"),
            "ciphertext_and_tag": base64.b64encode(encrypted).decode("ascii"),
        },
        "key_encryption": {"encrypted_dek": data_key["ciphertext"], "kek_id": key_name},
        "metadata": {"last_four": fictitious_key[-4:], "status": "local-proof"},
        "updated_at": datetime.now(timezone.utc),
    }

    with MongoClient(mongo_uri, serverSelectionTimeoutMS=10_000) as client:
        collection = client[database]["user_secrets"]
        try:
            collection.insert_one(document)
            stored = collection.find_one({"user_id": user_id, "provider": provider})
            assert stored is not None
            assert fictitious_key not in repr(stored)
            unwrapped = _vault_request(
                vault_addr,
                vault_token,
                f"transit/decrypt/{stored['key_encryption']['kek_id']}",
                {"ciphertext": stored["key_encryption"]["encrypted_dek"]},
            )
            decrypted = AESGCM(base64.b64decode(unwrapped["plaintext"])).decrypt(
                base64.b64decode(stored["encrypted_secret"]["nonce"]),
                base64.b64decode(stored["encrypted_secret"]["ciphertext_and_tag"]),
                aad,
            )
            assert decrypted.decode() == fictitious_key
        finally:
            collection.delete_one({"user_id": user_id, "provider": provider})
    print("OK: fictitious key encrypted, stored without plaintext, decrypted, and removed.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", help="local-only dotenv file, e.g. .env.vault-local-proof")
    parser.add_argument("--exercise-encryption", action="store_true")
    args = parser.parse_args()
    _load_environment(args.env_file)
    vault_addr = _setting("DMW_VAULT_PROOF_VAULT_ADDR", "http://127.0.0.1:18200")
    vault_token = _setting("DMW_VAULT_PROOF_VAULT_TOKEN", "dev-only-token")
    mongo_uri = _setting("DMW_VAULT_PROOF_MONGO_URI", "mongodb://127.0.0.1:27019/")
    try:
        check_services(vault_addr, mongo_uri)
        if args.exercise_encryption:
            exercise_encryption(vault_addr, vault_token, mongo_uri, _setting("DMW_VAULT_PROOF_MONGO_DATABASE", "dmw_vault_local_proof"), _setting("DMW_VAULT_PROOF_VAULT_KEY_NAME", "dmw-local-api-key"))
    except (AssertionError, requests.RequestException, ValueError) as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
