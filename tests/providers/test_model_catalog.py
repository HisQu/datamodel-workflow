import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from gta.capabilities import ModelCapabilities
from gta.completion.errors import AuthenticationError

from src.datamodel_workflow import model_catalog


@pytest.fixture
def catalogue(monkeypatch):
    calls = []

    async def discover(*, credentials_by_provider, prefer_live, text_generation_only):
        provider, credentials = next(iter(credentials_by_provider.items()))
        calls.append((provider, credentials.api_key, prefer_live, text_generation_only))
        return [ModelCapabilities("same-new-id", provider, None, None, None, "unknown")]

    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discover)
    return calls


def test_credentials_capture_is_explicit_and_does_not_mutate_environment():
    before = dict(os.environ)
    credentials = model_catalog.installation_credentials({
        "OPENAI_API_KEY_KISSKI": "legacy-test-key",
        "OPENAI_BASE_URL_KISSKI": "https://example.invalid/v1",
        "GEMINI_API_KEY": "google-test-key",
    })
    assert credentials["kisski"].api_key == "legacy-test-key"
    assert credentials["kisski"].base_url == "https://example.invalid/v1"
    assert credentials["google"].api_key == "google-test-key"
    assert dict(os.environ) == before
    assert model_catalog.installation_credentials({}) == {}


@pytest.mark.asyncio
async def test_dynamic_ids_keep_provider_identity_and_unknown_metadata(monkeypatch, catalogue):
    monkeypatch.setenv("KISSKI_API_KEY", "kisski-test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test-key")
    result = await model_catalog.build_model_catalog(use_case="ontology")
    real = [item for item in result["models"] if item["provider"] != "test"]
    assert {(item["provider"], item["provider_model_id"]) for item in real} == {
        ("kisski", "same-new-id"), ("openai", "same-new-id"),
    }
    assert all(item["context_window_tokens"] is None for item in real)
    assert all(item["supports_tools"] is None for item in real)
    assert all(item["is_available"] for item in real)
    assert set(catalogue) == {
        ("kisski", "kisski-test-key", False, True), ("openai", "openai-test-key", False, True),
    }
    assert result["default_provider"] == result["default_model"] == "test"


@pytest.mark.asyncio
@pytest.mark.parametrize("use_case,label", [("ner", "annotations"), ("ontology", "ontology")])
async def test_no_connections_preserves_explicit_free_test_mode(catalogue, use_case, label):
    result = await model_catalog.build_model_catalog(use_case=use_case)
    assert catalogue == []
    assert len(result["models"]) == 1
    assert result["models"][0]["display_name"] == f"Test mode (dummy {label})"
    assert result["default_model"] == result["default_provider"] == "test"


@pytest.mark.asyncio
async def test_default_requires_matching_provider_not_just_model(monkeypatch, catalogue):
    monkeypatch.setenv("KISSKI_API_KEY", "key")
    monkeypatch.setattr(model_catalog, "DEFAULT_ONTOLOGY_MODEL_NAME", "same-new-id")
    result = await model_catalog.build_model_catalog(use_case="ontology")
    assert (result["default_provider"], result["default_model"]) == ("kisski", "same-new-id")
    monkeypatch.setenv("DEFAULT_ONTOLOGY_PROVIDER", "openai")
    result = await model_catalog.build_model_catalog(use_case="ontology")
    assert result["default_provider"] == "test"


@pytest.mark.asyncio
async def test_provider_failure_does_not_hide_others_or_expose_error_text(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "configured")
    monkeypatch.setenv("GOOGLE_API_KEY", "configured")

    async def discover(*, credentials_by_provider, **kwargs):
        if "openai" in credentials_by_provider:
            raise AuthenticationError("sensitive transport detail must stay private")
        return [ModelCapabilities("models/new-google", "google", 128, None, None, "live")]

    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discover)
    result = await model_catalog.build_model_catalog()
    assert result["provider_status"]["openai"] == {
        "status": "unavailable", "error": "AuthenticationError",
    }
    assert [item["provider"] for item in result["models"]] == ["google"]
    assert result["models"][0]["display_name"] == "new-google"
    assert result["models"][0]["input_name"] == "models/new-google"
    assert result["models"][0]["provider_model_id"] == "models/new-google"
    assert "sensitive" not in str(result)
    assert result["default_provider"] is None


@pytest.mark.asyncio
async def test_google_display_prefix_only_keeps_provider_routing_identity(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "configured")
    monkeypatch.setenv("OPENAI_API_KEY", "configured")

    async def discover(*, credentials_by_provider, **kwargs):
        provider = next(iter(credentials_by_provider))
        return [ModelCapabilities("models/gemini-new", provider, None, None, None, "live")]

    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discover)
    result = await model_catalog.build_model_catalog()
    by_provider = {item["provider"]: item for item in result["models"]}
    assert by_provider["google"]["display_name"] == "gemini-new"
    assert by_provider["openai"]["display_name"] == "models/gemini-new"
    for provider in ("google", "openai"):
        assert by_provider[provider]["provider_model_id"] == "models/gemini-new"
        assert by_provider[provider]["input_name"] == "models/gemini-new"


@pytest.mark.asyncio
async def test_anthropic_discovery_does_not_enable_unsupported_legacy_generation(monkeypatch, catalogue):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-test-key")
    general = await model_catalog.build_model_catalog()
    assert general["models"][0]["provider"] == "anthropic"
    result = await model_catalog.build_model_catalog(use_case="ontology")
    assert [item["provider"] for item in result["models"]] == ["test"]


@pytest.mark.asyncio
async def test_context_lookup_receives_explicit_provider_and_credential(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "google-test-key")

    async def capabilities(model, *, provider, prefer_live, credentials):
        assert (model, provider, credentials.api_key) == ("same-new-id", "google", "google-test-key")
        return ModelCapabilities(model, provider, 128, None, None, "live")

    monkeypatch.setattr(model_catalog, "get_model_capabilities", capabilities)
    assert await model_catalog.get_model_context_window("same-new-id", provider="google") == (128, "live")
    assert await model_catalog.get_model_context_window("test", provider="test") == (None, "unknown")


@pytest.mark.asyncio
@pytest.mark.parametrize("use_case", ["ner", "ontology", "general"])
async def test_provider_inventory_is_filtered_only_for_generation(monkeypatch, use_case):
    """Exercise real GTA discovery through the DMW picker boundary, not a filter mock."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("KISSKI_API_KEY", "test-key")
    monkeypatch.setenv("DEFAULT_ANNOTATION_PROVIDER", "openai")
    monkeypatch.setenv("DEFAULT_ONTOLOGY_PROVIDER", "openai")
    monkeypatch.setattr(model_catalog, "DEFAULT_ANNOTATION_MODEL_NAME", "text-embedding-3-large")
    monkeypatch.setattr(model_catalog, "DEFAULT_ONTOLOGY_MODEL_NAME", "text-embedding-3-large")
    kept = {"o3-mini", "o4-mini", "gpt-4o", "future-vendor/model", "qwen3-omni-30b-a3b-instruct"}
    excluded = {"text-embedding-3-large", "tts-1", "whisper-1", "omni-moderation-latest", "sora-2"}

    async def inventory():
        for name in sorted(kept | excluded):
            yield SimpleNamespace(id=name)

    client = MagicMock()
    client.models.list.side_effect = inventory
    client.close = AsyncMock()
    monkeypatch.setattr("gta.capabilities.AsyncOpenAI", MagicMock(return_value=client))
    result = await model_catalog.build_model_catalog(use_case=use_case)
    actual = {(entry["provider"], entry["provider_model_id"]) for entry in result["models"]}
    expected_names = kept | excluded if use_case == "general" else kept
    expected = {(provider, name) for provider in ("openai", "kisski") for name in expected_names}
    if use_case != "general":
        expected.add(("test", "test"))
        assert result["default_model"] == result["default_provider"] == "test"
    assert actual == expected
    assert client.models.list.call_count == 2
    assert client.close.await_count == 2
