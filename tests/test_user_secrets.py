import base64

import pytest
from fastapi import HTTPException
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow import user_secrets
from src.datamodel_workflow.routes import api_keys


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(api_keys.create_api_keys_router())
    app.dependency_overrides[api_keys.get_current_user] = lambda: {"_id": "user-a"}
    return TestClient(app)


def test_vault_transit_payload_binds_ciphertext_to_user_and_provider(monkeypatch):
    captured = {}

    monkeypatch.setattr(
        user_secrets,
        "_vault_settings",
        lambda: ("https://vault", "token", "dmw-user-secrets", True, 10.0),
    )

    def fake_request(path, payload):
        captured["path"] = path
        captured["payload"] = payload
        return {"ciphertext": "vault:v1:opaque-value"}

    monkeypatch.setattr(user_secrets, "_vault_request", fake_request)
    ciphertext = user_secrets._encrypt_with_vault(
        user_id="user-a", provider="openai", api_key="sk-sensitive"
    )

    assert ciphertext == "vault:v1:opaque-value"
    assert captured["path"] == "transit/encrypt/dmw-user-secrets"
    assert base64.b64decode(captured["payload"]["plaintext"]) == b"sk-sensitive"
    assert (
        base64.b64decode(captured["payload"]["context"])
        == b"dmw-user-secrets:v1:user-a:openai"
    )


def test_vault_transit_decrypts_only_matching_context(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        user_secrets,
        "_vault_settings",
        lambda: ("https://vault", "token", "dmw-user-secrets", True, 10.0),
    )

    def fake_request(path, payload):
        captured["path"] = path
        captured["payload"] = payload
        return {"plaintext": base64.b64encode(b"sk-sensitive").decode("ascii")}

    monkeypatch.setattr(user_secrets, "_vault_request", fake_request)
    plaintext = user_secrets._decrypt_with_vault(
        user_id="user-a", provider="openai", ciphertext="vault:v1:opaque-value"
    )

    assert plaintext == "sk-sensitive"
    assert captured["path"] == "transit/decrypt/dmw-user-secrets"
    assert (
        base64.b64decode(captured["payload"]["context"])
        == b"dmw-user-secrets:v1:user-a:openai"
    )


def test_user_secret_endpoints_return_metadata_not_api_key(monkeypatch):
    async def fake_models(provider=None):
        return {"openai": ["gpt-test"], "google": [], "kisski": []}

    async def fake_store_secret(**kwargs):
        assert kwargs["user_id"] == "user-a"
        assert kwargs["api_key"] == "sk-sensitive"
        return {"provider": "openai", "last_four": "tive", "status": "valid"}

    async def fake_list_secret_metadata(user_id):
        assert user_id == "user-a"
        return [{"provider": "openai", "last_four": "tive", "status": "valid"}]

    async def fake_delete_secret(**kwargs):
        assert kwargs == {"user_id": "user-a", "provider": "openai"}
        return True

    monkeypatch.setattr(api_keys, "list_available_models", fake_models)
    monkeypatch.setattr(api_keys, "store_secret", fake_store_secret)
    monkeypatch.setattr(api_keys, "list_secret_metadata", fake_list_secret_metadata)
    monkeypatch.setattr(api_keys, "delete_secret", fake_delete_secret)

    client = _client()
    put_response = client.put(
        "/api/user-secrets/openai", json={"api_key": "sk-sensitive"}
    )
    list_response = client.get("/api/user-secrets")
    delete_response = client.delete("/api/user-secrets/openai")

    assert put_response.status_code == 200
    assert put_response.json()["secret"]["last_four"] == "tive"
    assert "sk-sensitive" not in put_response.text
    assert list_response.json()["secrets"] == [
        {"provider": "openai", "last_four": "tive", "status": "valid"}
    ]
    assert delete_response.json()["deleted"] is True


def test_put_user_secret_does_not_store_an_invalid_key(monkeypatch):
    async def fake_models(provider=None):
        return {"openai": [], "google": [], "kisski": []}

    async def must_not_store(**_kwargs):
        raise AssertionError("an invalid key must not be stored")

    monkeypatch.setattr(api_keys, "list_available_models", fake_models)
    monkeypatch.setattr(api_keys, "store_secret", must_not_store)

    response = _client().put(
        "/api/user-secrets/openai", json={"api_key": "sk-invalid"}
    )

    assert response.status_code == 200
    assert response.json() == {
        "success": False,
        "provider": "openai",
        "available_model_count": 0,
        "error": "no_models_available",
    }


@pytest.mark.asyncio
async def test_unavailable_user_secret_uses_server_fallback(monkeypatch):
    async def unavailable_secret(**_kwargs):
        raise HTTPException(status_code=503, detail="storage unavailable")

    monkeypatch.setattr(user_secrets, "get_secret", unavailable_secret)

    assert await user_secrets.get_secret_or_fallback(
        user_id="user-a", provider="openai"
    ) is None
