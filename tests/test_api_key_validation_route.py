import os

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.routes import api_keys


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(api_keys.create_api_keys_router())
    return TestClient(app)


def test_validate_api_key_reports_valid_when_provider_returns_models(monkeypatch):
    async def fake_list_available_models(provider=None):
        assert provider == "openai"
        assert os.environ["OPENAI_API_KEY"] == "sk-test"
        return {"openai": ["gpt-test"], "google": [], "kisski": []}

    monkeypatch.setattr(api_keys, "list_available_models", fake_list_available_models)
    monkeypatch.setenv("OPENAI_API_KEY", "server-key")

    response = _client().post(
        "/api/api-keys/validate",
        json={"provider": "openai", "api_key": "sk-test"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True
    assert response.json()["available_model_count"] == 1
    assert response.json()["error"] is None
    assert os.environ["OPENAI_API_KEY"] == "server-key"


def test_validate_api_key_reports_invalid_when_no_models_are_available(monkeypatch):
    async def fake_list_available_models(provider=None):
        return {"openai": [], "google": [], "kisski": []}

    monkeypatch.setattr(api_keys, "list_available_models", fake_list_available_models)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    response = _client().post(
        "/api/api-keys/validate",
        json={"provider": "google", "api_key": "bad-key"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert response.json()["available_model_count"] == 0
    assert response.json()["error"] == "no_models_available"
    assert response.json()["message"]
    assert "GOOGLE_API_KEY" not in os.environ


def test_validate_api_key_reports_invalid_when_provider_check_fails(monkeypatch):
    async def fake_list_available_models(provider=None):
        raise RuntimeError("provider rejected key")

    monkeypatch.setattr(api_keys, "list_available_models", fake_list_available_models)

    response = _client().post(
        "/api/api-keys/validate",
        json={"provider": "kisski", "api_key": "bad-key"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert response.json()["available_model_count"] == 0
    assert response.json()["error"] == "provider_check_failed"
    assert response.json()["message"]
