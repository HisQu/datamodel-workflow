"""Neutral generation discovery exposes the exact supported execution choice."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gta.capabilities import ModelCapabilities
from gta.completion import Credentials
from gta.completion.errors import UnavailableError

from datamodel_workflow.connections.models import ConnectionUnavailable
from datamodel_workflow.core.usage import ConnectionRoutingPolicy
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.routes.model_catalog import create_model_catalog_router
from datamodel_workflow.runtime import model_catalog
from datamodel_workflow.runtime.provider import validate_selection


def test_neutral_catalogue_exposes_scripted_demo_selection_without_provider_calls(
    monkeypatch,
):
    discovery = AsyncMock(side_effect=AssertionError("no external calls"))
    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discovery)
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "demo-owner",
        "permission_level": 1,
    }
    app.include_router(
        create_model_catalog_router(connections=AsyncMock(), runners=AsyncMock())
    )
    with TestClient(app) as client:
        legacy = client.get("/api/models/catalog?use_case=general")
        assert legacy.json()["models"] == []
        response = client.get("/api/models/catalog?text_generation_only=true")
    assert response.status_code == 200
    catalogue = response.json()
    assert catalogue["use_case"] == "general"
    assert (catalogue["default_provider"], catalogue["default_model"]) == (
        "test",
        "test",
    )
    assert len(catalogue["models"]) == 1
    entry = catalogue["models"][0]
    assert entry["is_available"] is True
    assert entry["display_name"] == "Test mode (scripted results)"
    assert entry["selection"] == {
        "provider": "test",
        "model": "test",
        "connection_id": "installation",
        "connection_mode": "api",
    }
    validate_selection(CompletionSelection.model_validate(entry["selection"]))
    discovery.assert_not_awaited()


@pytest.mark.parametrize("supports_tools", [None, False, True])
def test_catalogue_route_preserves_gta_unknown_capabilities(
    monkeypatch, supports_tools
):
    discovery = AsyncMock(
        return_value=[
            ModelCapabilities(
                "models/gemini-future", "google", None, None, supports_tools, "unknown"
            )
        ]
    )
    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discovery)
    connections, runners = AsyncMock(), AsyncMock()
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "demo-owner",
        "permission_level": 1,
    }
    app.include_router(
        create_model_catalog_router(
            connections=connections,
            runners=runners,
            routing_policy=ConnectionRoutingPolicy(allowed_routes=("installation",)),
            installation_credentials={"google": Credentials(api_key="fixture-only")},
        )
    )
    with TestClient(app) as client:
        response = client.get("/api/models/catalog?text_generation_only=true")
    assert response.status_code == 200
    entry = next(
        model for model in response.json()["models"] if model["provider"] == "google"
    )
    assert entry["context_window_tokens"] is None
    assert entry["max_output_tokens"] is None
    assert entry["supports_tools"] is supports_tools
    assert entry["capability_source"] == "unknown"
    assert entry["is_available"] is True
    assert entry["display_name"] == "gemini-future"
    assert entry["selection"] == {
        "provider": "google",
        "model": "models/gemini-future",
        "connection_id": "installation",
        "connection_mode": "api",
    }
    discovery.assert_awaited_once()
    assert discovery.await_args.kwargs["text_generation_only"] is True
    connections.assert_not_awaited()
    runners.assert_not_awaited()


@pytest.mark.asyncio
async def test_generation_filter_reuses_gta_and_preserves_raw_google_ids(monkeypatch):
    discovery = AsyncMock(
        return_value=[
            ModelCapabilities(
                "models/gemini-future", "google", None, None, False, "live"
            ),
            ModelCapabilities(
                "models/text-embedding-new", "google", None, None, False, "live"
            ),
        ]
    )
    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discovery)
    kwargs = {
        "routing_policy": ConnectionRoutingPolicy(allowed_routes=("installation",)),
        "installation_credentials": {"google": Credentials(api_key="fixture-only")},
    }
    general = await model_catalog.build_model_catalog(**kwargs)
    embedding = next(m for m in general["models"] if "embedding" in m["input_name"])
    assert embedding["selection"] is None and embedding["is_available"] is False
    filtered = await model_catalog.build_model_catalog(
        text_generation_only=True, **kwargs
    )
    assert discovery.await_args.kwargs["text_generation_only"] is True
    assert [m["input_name"] for m in filtered["models"]] == [
        "models/gemini-future",
        "test",
    ]
    model = filtered["models"][0]
    assert model["display_name"] == "gemini-future"
    assert (
        model["selection"].model == model["provider_model_id"] == "models/gemini-future"
    )


@pytest.mark.asyncio
async def test_unavailable_provider_never_exposes_executable_cached_models(monkeypatch):
    monkeypatch.setattr(
        model_catalog,
        "list_registered_model_capabilities",
        AsyncMock(side_effect=UnavailableError("private provider failure")),
    )
    result = await model_catalog.build_model_catalog(
        text_generation_only=True,
        routing_policy=ConnectionRoutingPolicy(allowed_routes=("installation",)),
        installation_credentials={"openai": Credentials(api_key="fixture-only")},
    )
    assert [model["provider"] for model in result["models"]] == ["test"]
    assert result["provider_status"]["openai"] == {
        "status": "unavailable",
        "error": "UnavailableError",
    }
    assert "private provider failure" not in str(result)


@pytest.mark.asyncio
async def test_local_unsupported_transport_is_not_executable_and_embedding_is_hidden():
    runners = SimpleNamespace(
        catalogue=AsyncMock(
            return_value={
                "label": "Selected device",
                "reported_providers": [
                    {
                        "provider": "kisski",
                        "ready": True,
                        "models": [{"id": "future-text"}],
                    },
                    {
                        "provider": "openai",
                        "ready": True,
                        "models": [{"id": "text-embedding-new"}],
                    },
                    {
                        "provider": "anthropic",
                        "ready": False,
                        "models": [{"id": "offline"}],
                    },
                ],
            }
        )
    )
    result = await model_catalog.build_local_model_catalog(
        use_case="general",
        text_generation_only=True,
        owner_id="alice",
        device_id="device-one",
        runners=runners,
    )
    runners.catalogue.assert_awaited_once_with("alice", "device-one")
    assert len(result["models"]) == 1
    assert result["models"][0]["input_name"] == "future-text"
    assert result["models"][0]["selection"] is None
    assert result["models"][0]["is_available"] is False
    assert result["connection_status"]["device-one"]["status"] == "unavailable"


@pytest.mark.asyncio
async def test_neutral_personal_selection_remains_bound_to_authorized_owner(
    monkeypatch,
):
    discovery = AsyncMock(
        return_value=[
            ModelCapabilities("same-new-id", "openai", None, None, False, "live")
        ]
    )
    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discovery)

    async def metadata(owner_id, connection_id):
        if (owner_id, connection_id) != ("alice", "alice-key"):
            return None
        return SimpleNamespace(
            id="alice-key", provider="openai", label="Alice key", status="active"
        )

    connections = SimpleNamespace(
        metadata=AsyncMock(side_effect=metadata),
        credentials=AsyncMock(return_value=Credentials(api_key="alice-only")),
    )
    result = await model_catalog.build_model_catalog(
        text_generation_only=True,
        connection_id="alice-key",
        owner_id="alice",
        personal_connections=connections,
    )
    selection = result["models"][0]["selection"]
    assert selection.connection_id == "alice-key" and selection.model == "same-new-id"
    assert not any(model["provider"] == "test" for model in result["models"])
    connections.credentials.assert_awaited_once_with("alice", "alice-key", "openai")
    with pytest.raises(ConnectionUnavailable):
        await model_catalog.build_model_catalog(
            text_generation_only=True,
            connection_id="alice-key",
            owner_id="bob",
            personal_connections=connections,
        )
    assert discovery.await_count == connections.credentials.await_count == 1


@pytest.mark.asyncio
async def test_explicit_filter_false_keeps_legacy_caller_catalogue_unfiltered(
    monkeypatch,
):
    discovery = AsyncMock(return_value=[])
    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discovery)
    result = await model_catalog.build_model_catalog(
        use_case="ontology",
        text_generation_only=False,
        routing_policy=ConnectionRoutingPolicy(allowed_routes=("installation",)),
        installation_credentials={"openai": Credentials(api_key="fixture-only")},
    )
    assert discovery.await_args.kwargs["text_generation_only"] is False
    assert result["models"] == [] and result["default_model"] is None
