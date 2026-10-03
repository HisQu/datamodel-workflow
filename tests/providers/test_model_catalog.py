import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gta.capabilities import ModelCapabilities
from gta.completion import Credentials

from datamodel_workflow.runtime import model_catalog
from datamodel_workflow.connections.models import ConnectionUnavailable
from datamodel_workflow.runtime.credentials import installation_credentials
from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.routes.model_catalog import create_model_catalog_router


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
    credentials = installation_credentials(
        {
            "OPENAI_API_KEY_KISSKI": "legacy-test-key",
            "OPENAI_BASE_URL_KISSKI": "https://example.invalid/v1",
            "GEMINI_API_KEY": "google-test-key",
        }
    )
    assert credentials["kisski"].api_key == "legacy-test-key"
    assert credentials["kisski"].base_url == "https://example.invalid/v1"
    assert credentials["google"].api_key == "google-test-key"
    assert dict(os.environ) == before
    assert installation_credentials({}) == {}


def test_installation_alias_priority_preserves_exact_selected_credentials():
    credentials = installation_credentials(
        {
            "KISSKI_API_KEY": " primary-kisski ",
            "OPENAI_API_KEY_KISSKI": "fallback-kisski",
            "KISSKI_BASE_URL": "https://primary.invalid/v1",
            "OPENAI_BASE_URL_KISSKI": "https://fallback.invalid/v1",
            "GOOGLE_API_KEY": "  ",
            "GEMINI_API_KEY": "fallback-google",
            "OPENAI_API_KEY": "primary-openai",
            "ANTHROPIC_API_KEY": "primary-anthropic",
        }
    )
    assert list(credentials) == ["kisski", "google", "openai", "anthropic"]
    assert credentials["kisski"].api_key == " primary-kisski "
    assert credentials["kisski"].base_url == "https://primary.invalid/v1"
    assert credentials["google"].api_key == "fallback-google"
    assert credentials["openai"].api_key == "primary-openai"
    assert credentials["anthropic"].api_key == "primary-anthropic"


@pytest.mark.asyncio
async def test_installation_environment_keys_cannot_expose_billable_models(
    monkeypatch, catalogue
):
    monkeypatch.setenv("KISSKI_API_KEY", "kisski-test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test-key")
    result = await model_catalog.build_model_catalog(use_case="ontology")
    assert [item["provider"] for item in result["models"]] == ["test"]
    assert catalogue == []
    assert result["default_provider"] == result["default_model"] == "test"


@pytest.mark.asyncio
@pytest.mark.parametrize("use_case", ("ner", "ontology"))
async def test_no_connections_preserves_explicit_free_test_mode(catalogue, use_case):
    result = await model_catalog.build_model_catalog(use_case=use_case)
    assert catalogue == []
    assert len(result["models"]) == 1
    assert result["models"][0]["display_name"] == "Test mode (scripted results)"
    assert result["default_model"] == result["default_provider"] == "test"


@pytest.mark.asyncio
async def test_installation_default_stays_synthetic_when_env_default_is_configured(
    monkeypatch, catalogue
):
    monkeypatch.setenv("KISSKI_API_KEY", "key")
    result = await model_catalog.build_model_catalog(use_case="ontology")
    assert (result["default_provider"], result["default_model"]) == ("test", "test")
    monkeypatch.setenv("DEFAULT_ONTOLOGY_PROVIDER", "openai")
    result = await model_catalog.build_model_catalog(use_case="ontology")
    assert result["default_provider"] == "test"
    assert catalogue == []


@pytest.mark.asyncio
async def test_installation_anthropic_key_does_not_expose_models(
    monkeypatch, catalogue
):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-test-key")
    general = await model_catalog.build_model_catalog()
    assert general["models"] == []
    result = await model_catalog.build_model_catalog(use_case="ontology")
    assert [item["provider"] for item in result["models"]] == ["test"]


@pytest.mark.asyncio
@pytest.mark.parametrize("use_case", ["ner", "ontology"])
async def test_owned_anthropic_connection_is_discovered_for_workflows(
    catalogue, use_case
):
    class OwnerConnections:
        async def metadata(self, owner_id, connection_id):
            assert (owner_id, connection_id) == ("alice", "anthropic-one")
            return SimpleNamespace(
                id=connection_id,
                provider="anthropic",
                label="Research key",
                status="active",
            )

        async def credentials(self, owner_id, connection_id, provider):
            assert (owner_id, connection_id, provider) == (
                "alice",
                "anthropic-one",
                "anthropic",
            )
            return Credentials(api_key="owned-key")

    result = await model_catalog.build_model_catalog(
        use_case=use_case,
        owner_id="alice",
        connection_id="anthropic-one",
        personal_connections=OwnerConnections(),
    )

    assert [
        (entry["provider"], entry["provider_model_id"]) for entry in result["models"]
    ] == [
        ("anthropic", "same-new-id"),
    ]
    assert result["provider_status"]["anthropic"] == {"status": "available"}
    assert catalogue == [("anthropic", "owned-key", False, True)]


@pytest.mark.asyncio
async def test_personal_catalogue_discovers_only_selected_connection(
    monkeypatch,
    catalogue,
):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("KISSKI_API_KEY", raising=False)

    class OwnerConnections:
        async def credentials(self, owner_id, connection_id, provider):
            assert (owner_id, connection_id, provider) == ("alice", "first", "openai")
            return Credentials(api_key="personal-secret")

        async def metadata(self, owner_id, connection_id):
            assert owner_id == "alice"
            if connection_id == "revoked":
                return SimpleNamespace(status="revoked")
            return SimpleNamespace(
                id="first", provider="openai", label="Project key", status="active"
            )

    installation = await model_catalog.build_model_catalog(use_case="ner")
    assert all(
        item["connection_id"] == "installation" for item in installation["models"]
    )
    result = await model_catalog.build_model_catalog(
        use_case="ner",
        connection_id="first",
        owner_id="alice",
        personal_connections=OwnerConnections(),
    )
    personal = [item for item in result["models"] if item["connection_id"] == "first"]
    assert [
        (item["provider_model_id"], item["connection_label"]) for item in personal
    ] == [
        ("same-new-id", "Project key"),
    ]
    assert result["connection_status"]["first"] == {"status": "available"}
    assert result["provider_status"]["openai"] == {"status": "available"}
    assert result["default_model"] is None and result["default_provider"] is None
    assert catalogue == [("openai", "personal-secret", False, True)]
    assert personal[0]["selection"].model_dump(mode="json") == {
        "provider": "openai",
        "model": "same-new-id",
        "connection_id": "first",
        "connection_mode": "api",
    }
    with pytest.raises(ConnectionUnavailable) as failure:
        await model_catalog.build_model_catalog(
            use_case="ner",
            connection_id="revoked",
            owner_id="alice",
            personal_connections=OwnerConnections(),
        )
    assert failure.value.code == "connection.unavailable"
    assert len(catalogue) == 1


@pytest.mark.asyncio
async def test_personal_catalogue_drops_connection_revoked_during_discovery(
    monkeypatch,
    catalogue,
):
    class RevokedDuringDiscovery:
        async def credentials(self, owner_id, connection_id, provider):
            return Credentials(api_key="key")

        async def metadata(self, owner_id, connection_id):
            self.calls += 1
            return SimpleNamespace(
                id=connection_id,
                provider="openai",
                label="Old",
                status="active" if self.calls == 1 else "revoked",
            )

        calls = 0

    with pytest.raises(ConnectionUnavailable) as failure:
        await model_catalog.build_model_catalog(
            use_case="ontology",
            connection_id="formerly-active",
            owner_id="alice",
            personal_connections=RevokedDuringDiscovery(),
        )
    assert failure.value.code == "connection.unavailable"


@pytest.mark.parametrize(
    "query",
    [
        "?connection_id=personal",
        "?connection_mode=local&connection_id=device",
    ],
)
def test_personal_catalogue_requires_authorized_account(monkeypatch, query):
    app = FastAPI()
    app.include_router(
        create_model_catalog_router(connections=AsyncMock(), runners=AsyncMock())
    )
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "unapproved",
        "permission_level": 0,
    }
    called = []

    async def catalog(**kwargs):
        called.append(kwargs)
        return {
            "use_case": kwargs["use_case"],
            "default_model": None,
            "default_provider": None,
            "models": [],
            "provider_status": {},
            "connection_status": {},
        }

    monkeypatch.setattr(
        "datamodel_workflow.routes.model_catalog.build_model_catalog", catalog
    )
    with TestClient(app) as client:
        denied = client.get("/api/models/catalog" + query)
        assert denied.status_code == 403
        assert called == []
        installation = client.get("/api/models/catalog")
        assert installation.status_code == 200
        assert len(called) == 1


@pytest.mark.parametrize(
    "failure", [KeyError("private missing field"), ValueError("private SDK response")]
)
def test_unexpected_catalogue_failures_are_safe_server_errors(
    monkeypatch, caplog, failure
):
    app = FastAPI()
    app.include_router(
        create_model_catalog_router(connections=AsyncMock(), runners=AsyncMock())
    )
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}

    async def catalogue(**_kwargs):
        raise failure

    monkeypatch.setattr(
        "datamodel_workflow.routes.model_catalog.build_model_catalog", catalogue
    )
    with TestClient(app) as client:
        response = client.get("/api/models/catalog")
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "internal_error"
    assert str(failure) not in response.text + caplog.text
    assert response.json()["detail"]["error_id"] in caplog.text


@pytest.mark.asyncio
async def test_local_catalogue_preserves_discovered_identifiers_and_device_readiness():
    runners = SimpleNamespace(
        catalogue=AsyncMock(
            return_value={
                "label": "My laptop",
                "reported_providers": [
                    {
                        "provider": "anthropic",
                        "ready": True,
                        "models": [
                            {
                                "id": "sdk-offered-model",
                                "label": "Claude from this device",
                            },
                        ],
                    },
                    {
                        "provider": "google",
                        "ready": False,
                        "models": [{"id": "unverified"}],
                    },
                ],
            }
        )
    )
    result = await model_catalog.build_local_model_catalog(
        use_case="ontology",
        owner_id="owner",
        device_id="device",
        runners=runners,
    )
    runners.catalogue.assert_awaited_once_with("owner", "device")
    assert result["default_model"] is None
    assert len(result["models"]) == 1
    model = result["models"][0]
    assert (
        model["provider"],
        model["provider_model_id"],
        model["connection_id"],
        model["connection_mode"],
    ) == ("anthropic", "sdk-offered-model", "device", "local")
    assert model["display_name"] == "Claude from this device"
    assert model["context_window_tokens"] is None
    assert model["selection"].model_dump(mode="json") == {
        "provider": "anthropic",
        "model": "sdk-offered-model",
        "connection_id": "device",
        "connection_mode": "local",
    }


@pytest.mark.asyncio
async def test_local_catalogue_does_not_fall_back_to_installation_when_offline():
    runners = SimpleNamespace(
        catalogue=AsyncMock(
            return_value={
                "label": "Offline laptop",
                "reported_providers": [
                    {
                        "provider": "anthropic",
                        "ready": False,
                        "models": [{"id": "known-model"}],
                    },
                ],
            }
        )
    )
    result = await model_catalog.build_local_model_catalog(
        use_case="ontology",
        owner_id="owner",
        device_id="device",
        runners=runners,
    )
    assert result["models"] == []
    assert result["connection_status"]["device"]["status"] == "unavailable"


@pytest.mark.asyncio
async def test_explicit_installation_policy_discovers_only_injected_credentials(
    catalogue,
):
    from datamodel_workflow.core.usage import ConnectionRoutingPolicy

    result = await model_catalog.build_model_catalog(
        use_case="ontology",
        routing_policy=ConnectionRoutingPolicy(allowed_routes=("installation",)),
        installation_credentials={
            "openai": Credentials(api_key="explicit-instance-fixture")
        },
    )
    entries = [item for item in result["models"] if item["provider"] != "test"]
    assert len(entries) == 1
    assert (entries[0]["provider"], entries[0]["connection_id"]) == (
        "openai",
        "installation",
    )
    assert catalogue == [("openai", "explicit-instance-fixture", False, True)]
    assert result["default_model"] == "test"


@pytest.mark.asyncio
async def test_route_policy_rejects_discovery_before_secret_or_local_access(catalogue):
    from datamodel_workflow.core.usage import ConnectionRoutingPolicy

    policy = ConnectionRoutingPolicy(allowed_routes=())
    with pytest.raises(ConnectionUnavailable) as failure:
        await model_catalog.build_model_catalog(
            connection_id="personal",
            owner_id="alice",
            personal_connections=AsyncMock(),
            routing_policy=policy,
        )
    assert failure.value.code == "connection.route.not_permitted"
    runners = AsyncMock()
    with pytest.raises(ConnectionUnavailable) as failure:
        await model_catalog.build_local_model_catalog(
            use_case="ontology",
            owner_id="alice",
            device_id="device",
            runners=runners,
            routing_policy=policy,
        )
    assert failure.value.code == "connection.route.not_permitted"
    assert catalogue == []
    runners.catalogue.assert_not_called()


def test_installation_discovery_requires_authorized_account_when_enabled(monkeypatch):
    from datamodel_workflow.core.usage import ConnectionRoutingPolicy

    app = FastAPI()
    app.include_router(
        create_model_catalog_router(
            connections=AsyncMock(),
            runners=AsyncMock(),
            routing_policy=ConnectionRoutingPolicy(allowed_routes=("installation",)),
            installation_credentials={"openai": Credentials(api_key="dummy")},
        )
    )
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "unapproved",
        "permission_level": 0,
    }
    called = []

    async def catalog(**kwargs):
        called.append(kwargs)
        return {
            "use_case": kwargs["use_case"],
            "default_model": None,
            "default_provider": None,
            "models": [],
            "provider_status": {},
            "connection_status": {},
        }

    monkeypatch.setattr(
        "datamodel_workflow.routes.model_catalog.build_model_catalog", catalog
    )
    with TestClient(app) as client:
        assert client.get("/api/models/catalog").status_code == 403
    assert called == []


def test_dynamic_policy_revocation_precedes_installation_discovery(monkeypatch):
    from datamodel_workflow.core.usage import ConnectionRoutingPolicy

    policy_reader = AsyncMock(
        side_effect=[
            ConnectionRoutingPolicy(allowed_routes=("installation",)),
            ConnectionRoutingPolicy(allowed_routes=()),
        ]
    )
    discovery = AsyncMock(
        return_value=[
            ModelCapabilities("fixture-model", "openai", None, None, False, "unknown")
        ]
    )
    monkeypatch.setattr(model_catalog, "list_registered_model_capabilities", discovery)
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "alice",
        "permission_level": 1,
    }
    app.include_router(
        create_model_catalog_router(
            connections=AsyncMock(),
            runners=AsyncMock(),
            routing_policy_reader=policy_reader,
            installation_credentials={"openai": Credentials(api_key="fixture")},
        )
    )
    with TestClient(app) as client:
        assert client.get("/api/models/catalog").status_code == 200
        discovery.assert_awaited_once()
        discovery.reset_mock()
        assert client.get("/api/models/catalog").status_code == 200
        discovery.assert_not_awaited()
    assert policy_reader.await_count == 2


@pytest.mark.asyncio
async def test_bootstrap_keeps_settings_separate_from_installed_catalogue_and_worker_key(
    monkeypatch, catalogue
):
    from pathlib import Path
    from datamodel_workflow.runtime.settings import bootstrap as runtime_env

    for name in (
        "KISSKI_API_KEY",
        "OPENAI_API_KEY_KISSKI",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(
        "DMW_PROJECT__CONNECTION_POLICY__ALLOWED_ROUTES", '["installation"]'
    )
    monkeypatch.setenv("OPENAI_API_KEY", "before-bootstrap-fixture")

    def dotenv(path: Path, *, override: bool):
        if override:
            monkeypatch.setenv("OPENAI_API_KEY", "initialized-runtime-fixture")
        return True

    monkeypatch.setattr(runtime_env, "load_dotenv", dotenv)
    from datamodel_workflow.runtime.settings.application import (
        capture_application_environment,
    )

    settings_environment = capture_application_environment()
    assert "OPENAI_API_KEY" not in settings_environment
    settings = runtime_env.load_application_runtime(environ=settings_environment)
    captured = installation_credentials()
    assert captured["openai"].api_key == "initialized-runtime-fixture"
    assert "initialized-runtime-fixture" not in settings.model_dump_json()
    assert "before-bootstrap-fixture" not in settings.model_dump_json()
    result = await model_catalog.build_model_catalog(
        use_case="ontology",
        routing_policy=settings.project.connection_policy,
        installation_credentials=captured,
    )
    assert any(entry["provider"] == "openai" for entry in result["models"])
    assert catalogue == [("openai", "initialized-runtime-fixture", False, True)]
