"""Vault-Transit-backed user-owned provider credentials.

MongoDB contains Vault ciphertext and non-sensitive metadata only. Vault Transit
key material never enters DMW or browser storage.
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncIterator, Literal

import requests
from fastapi import HTTPException
from MongoDBAPI.database_connector import get_collection

from gta.model_definitions import (
    GOOGLE_API_KEY_ENV,
    KISSKI_API_KEY_ENV,
    OPENAI_API_KEY_ENV,
    resolve_model_api,
)

ApiProvider = Literal["openai", "google", "kisski"]
USER_SECRETS_COLLECTION = "user_secrets"


@dataclass(frozen=True)
class VaultSettings:
    address: str
    token: str
    transit_key: str
    verify: str | bool
    timeout: float


_PROVIDER_ENV = {
    "openai": OPENAI_API_KEY_ENV,
    "google": GOOGLE_API_KEY_ENV,
    "kisski": KISSKI_API_KEY_ENV,
}
_PROVIDER_ENV_LOCK = asyncio.Lock()
logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _vault_context(*, user_id: str, provider: ApiProvider) -> str:
    value = f"dmw-user-secrets:v1:{user_id}:{provider}".encode("utf-8")
    return base64.b64encode(value).decode("ascii")


def _vault_settings() -> VaultSettings:
    address = os.getenv("VAULT_ADDR", "").strip().rstrip("/")
    token_file = os.getenv("VAULT_TOKEN_FILE", "").strip()
    transit_key = os.getenv("VAULT_TRANSIT_KEY", "dmw-user-secrets").strip()
    ca_cert = os.getenv("VAULT_CACERT", "").strip()
    if not address.startswith("https://") or not token_file or not transit_key:
        raise HTTPException(
            status_code=503,
            detail="User API-key storage is not configured on this server.",
        )
    try:
        token = Path(token_file).read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise HTTPException(
            status_code=503,
            detail="User API-key storage is not configured on this server.",
        ) from exc
    if not token:
        raise HTTPException(
            status_code=503,
            detail="User API-key storage is not configured on this server.",
        )
    if ca_cert and not Path(ca_cert).is_file():
        raise HTTPException(
            status_code=503,
            detail="User API-key storage is not configured on this server.",
        )
    try:
        timeout = max(1.0, float(os.getenv("VAULT_TIMEOUT_SECONDS", "10")))
    except ValueError:
        timeout = 10.0
    return VaultSettings(
        address=address,
        token=token,
        transit_key=transit_key,
        verify=ca_cert or True,
        timeout=timeout,
    )


def _vault_request(
    path: str,
    payload: dict[str, str],
    *,
    settings: VaultSettings | None = None,
) -> dict[str, object]:
    settings = settings or _vault_settings()
    try:
        response = requests.post(
            f"{settings.address}/v1/{path}",
            json=payload,
            headers={"X-Vault-Token": settings.token},
            timeout=settings.timeout,
            verify=settings.verify,
        )
        response.raise_for_status()
        response_data = response.json()
    except (requests.RequestException, ValueError):
        # Never log Vault response bodies or exceptions: both can contain
        # sensitive request metadata.
        raise HTTPException(
            status_code=503, detail="User API-key storage is temporarily unavailable."
        ) from None
    data = response_data.get("data") if isinstance(response_data, dict) else None
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=503, detail="User API-key storage is temporarily unavailable."
        )
    return data


def _encrypt_with_vault(*, user_id: str, provider: ApiProvider, api_key: str) -> str:
    settings = _vault_settings()
    data = _vault_request(
        f"transit/encrypt/{settings.transit_key}",
        {
            "plaintext": base64.b64encode(api_key.encode("utf-8")).decode("ascii"),
            "context": _vault_context(user_id=user_id, provider=provider),
        },
        settings=settings,
    )
    ciphertext = data.get("ciphertext")
    if not isinstance(ciphertext, str) or not ciphertext.startswith("vault:"):
        raise HTTPException(
            status_code=503, detail="User API-key storage is temporarily unavailable."
        )
    return ciphertext


def _decrypt_with_vault(*, user_id: str, provider: ApiProvider, ciphertext: str) -> str:
    settings = _vault_settings()
    data = _vault_request(
        f"transit/decrypt/{settings.transit_key}",
        {
            "ciphertext": ciphertext,
            "context": _vault_context(user_id=user_id, provider=provider),
        },
        settings=settings,
    )
    plaintext = data.get("plaintext")
    if not isinstance(plaintext, str):
        raise HTTPException(status_code=503, detail="Stored API key cannot be read.")
    try:
        return base64.b64decode(plaintext, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(
            status_code=503, detail="Stored API key cannot be read."
        ) from None


async def ensure_user_secret_indexes() -> None:
    collection = await _user_secrets_collection()
    await collection.create_index([("user_id", 1), ("provider", 1)], unique=True)


async def _user_secrets_collection():
    return await get_collection(
        os.getenv("MONGO_DB", "UserData"), USER_SECRETS_COLLECTION
    )


async def list_secret_metadata(user_id: str) -> list[dict[str, object]]:
    collection = await _user_secrets_collection()
    cursor = collection.find(
        {"user_id": user_id},
        {"_id": 0, "provider": 1, "last_four": 1, "status": 1, "updated_at": 1},
    ).sort("provider", 1)
    return [document async for document in cursor]


async def store_secret(
    *, user_id: str, provider: ApiProvider, api_key: str, status: str = "valid"
) -> dict[str, object]:
    collection = await _user_secrets_collection()
    ciphertext = await asyncio.to_thread(
        _encrypt_with_vault, user_id=user_id, provider=provider, api_key=api_key
    )
    now = _now()
    last_four = api_key[-4:]
    document = {
        "user_id": user_id,
        "provider": provider,
        "vault_ciphertext": ciphertext,
        "last_four": last_four,
        "status": status,
        "updated_at": now,
    }
    await collection.update_one(
        {"user_id": user_id, "provider": provider},
        {"$set": document, "$setOnInsert": {"created_at": now, "schema_version": 2}},
        upsert=True,
    )
    return {
        "provider": provider,
        "last_four": last_four,
        "status": status,
        "updated_at": now,
    }


async def delete_secret(*, user_id: str, provider: ApiProvider) -> bool:
    collection = await _user_secrets_collection()
    result = await collection.delete_one({"user_id": user_id, "provider": provider})
    return bool(result.deleted_count)


async def get_secret(*, user_id: str, provider: ApiProvider) -> str | None:
    collection = await _user_secrets_collection()
    document = await collection.find_one(
        {"user_id": user_id, "provider": provider}, {"vault_ciphertext": 1}
    )
    if not document:
        return None
    ciphertext = document.get("vault_ciphertext")
    if not isinstance(ciphertext, str):
        raise HTTPException(status_code=503, detail="Stored API key cannot be read.")
    return await asyncio.to_thread(
        _decrypt_with_vault,
        user_id=user_id,
        provider=provider,
        ciphertext=ciphertext,
    )


async def get_secret_or_fallback(*, user_id: str, provider: ApiProvider) -> str | None:
    """Return the user key when readable, otherwise allow the server fallback.

    A stored but temporarily unreadable user key must not disable the documented
    provider key configured by the server in `.env`.
    """
    try:
        return await get_secret(user_id=user_id, provider=provider)
    except HTTPException as exc:
        if exc.status_code != 503:
            raise
        logger.warning(
            "User-owned %s key is unavailable; using the server fallback.", provider
        )
        return None


async def get_secret_for_model(
    *, user_id: str, model_name: str
) -> tuple[ApiProvider | None, str | None]:
    try:
        _provider_model_id, provider = resolve_model_api(model_name)
    except Exception:
        return None, None
    return provider, await get_secret_or_fallback(user_id=user_id, provider=provider)


@asynccontextmanager
async def provider_key_scope_for_model(
    *, user_id: str, model_name: str
) -> AsyncIterator[None]:
    """Resolve a user's key immediately before the provider call."""
    provider, api_key = await get_secret_for_model(
        user_id=user_id, model_name=model_name
    )
    async with provider_key_scope(provider, api_key):
        yield


@asynccontextmanager
async def provider_key_scope(
    provider: ApiProvider | None, api_key: str | None
) -> AsyncIterator[None]:
    """Expose a decrypted key only while GTA reads its provider environment."""
    if not api_key:
        yield
        return

    if provider is None:
        raise ValueError("A provider is required when using a user-owned API key.")

    env_name = _PROVIDER_ENV[provider]
    async with _PROVIDER_ENV_LOCK:
        previous_value = os.environ.get(env_name)
        os.environ[env_name] = api_key
        try:
            yield
        finally:
            if previous_value is None:
                os.environ.pop(env_name, None)
            else:
                os.environ[env_name] = previous_value
