"""Public HTTP views retain declared fields while filtering added private state."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.api import WorkflowHTTPClient, WorkflowHTTPError
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_user,
    get_current_user,
)
from datamodel_workflow.routes.model_catalog import create_model_catalog_router
from datamodel_workflow.routes.runners import create_runners_router
from datamodel_workflow.routes.import_responses import ImportRecord, ImportPreview


def test_catalogue_http_filters_private_discovery_fields_and_keeps_capabilities(
    monkeypatch,
):
    item = {
        "input_name": "model",
        "display_name": "Model",
        "provider": "openai",
        "provider_model_id": "model",
        "context_window_tokens": 10000,
        "max_output_tokens": 2000,
        "supports_tools": True,
        "capability_source": "provider",
        "is_available": True,
        "connection_id": "installation",
        "connection_label": "Installation",
        "selection": {
            "provider": "openai",
            "model": "model",
            "connection_id": "installation",
            "connection_mode": "api",
        },
    }
    payload = {
        "use_case": "general",
        "default_model": None,
        "default_provider": None,
        "models": [{**item, "api_key": "private-key"}],
        "provider_status": {
            "openai": {"status": "available", "credential": "private-key"}
        },
        "connection_status": {},
        "owner_id": "private-owner",
    }
    monkeypatch.setattr(
        "datamodel_workflow.routes.model_catalog.build_model_catalog",
        AsyncMock(return_value=payload),
    )
    app = FastAPI()
    app.include_router(
        create_model_catalog_router(connections=AsyncMock(), runners=AsyncMock())
    )
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "reader",
        "permission_level": 0,
    }
    with TestClient(app) as client:
        response = client.get("/api/models/catalog")
        schema = client.get("/openapi.json").json()
    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        **{
            key: value
            for key, value in payload.items()
            if key not in {"models", "provider_status", "owner_id"}
        },
        "models": [item],
        "provider_status": {"openai": {"status": "available"}},
    }
    model_schema = schema["components"]["schemas"]["ModelCapability"]
    assert set(model_schema["properties"]) == {*item, "connection_mode"}
    assert model_schema["properties"]["selection"]["anyOf"] == [
        {"$ref": "#/components/schemas/CompletionSelection"},
        {"type": "null"},
    ]
    selected = CompletionSelection.model_validate(
        response.json()["models"][0]["selection"]
    )
    assert selected.model_dump(mode="json") == item["selection"]
    assert schema["paths"]["/api/models/catalog"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"] == {
        "$ref": "#/components/schemas/ModelCatalogue",
    }


def test_runner_http_filters_storage_credentials_and_preserves_timestamp():
    now = datetime(2026, 9, 30, 12, 0, tzinfo=UTC)
    provider = {
        "provider": "openai",
        "installed": True,
        "auth_state": "signed_in",
        "models": [{"id": "model", "label": "Model", "token": "private-model"}],
        "ready": True,
        "credential": "private-provider",
    }
    device = {
        "id": "device",
        "label": "Laptop",
        "status": "active",
        "online": True,
        "ready": True,
        "created_at": now,
        "last_seen_at": now,
        "revoked_at": None,
        "reported_providers": [provider],
        "credential_hash": "private-device",
    }
    service = SimpleNamespace(list_page=AsyncMock(return_value=([device], None)))
    app = FastAPI()

    async def service_factory():
        return service

    app.include_router(create_runners_router(service_factory))
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "owner"}
    with TestClient(app) as client:
        response = client.get("/api/runners")
    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                **{
                    key: value
                    for key, value in device.items()
                    if key
                    not in {
                        "created_at",
                        "last_seen_at",
                        "reported_providers",
                        "credential_hash",
                    }
                },
                "created_at": now.isoformat(),
                "last_seen_at": now.isoformat(),
                "reported_providers": [
                    {
                        "provider": "openai",
                        "installed": True,
                        "auth_state": "signed_in",
                        "models": [{"id": "model", "label": "Model"}],
                        "ready": True,
                    }
                ],
            }
        ],
        "next_cursor": None,
    }


@pytest.mark.parametrize(
    "body", [{}, {"access_token": 42}, {"access_token": None}, ["private-value"]]
)
def test_workflow_client_rejects_malformed_typed_login_without_storing_it(
    monkeypatch, body
):
    response = SimpleNamespace(status_code=200, json=lambda: body)
    monkeypatch.setattr(
        "datamodel_workflow.api.requests.post", lambda *args, **kwargs: response
    )
    client = WorkflowHTTPClient(
        base_url="http://localhost", login="reader", password="test"
    )
    with pytest.raises(WorkflowHTTPError) as failure:
        client._authenticate()
    assert failure.value.status_code == 502
    assert failure.value.body == {
        "detail": "Authentication response lacks access_token"
    }
    assert client._token is None


def test_import_projection_keeps_research_metadata_and_filters_private_record_fields():
    value = {
        "document_id": "record",
        "row_locator": "json:1",
        "metadata": {"author": "Researcher"},
        "proposed": None,
        "current": None,
        "base": None,
        "original_bytes": "private",
    }
    assert ImportRecord.model_validate(value).model_dump(exclude_unset=True) == {
        key: entry for key, entry in value.items() if key != "original_bytes"
    }
    properties = ImportPreview.model_json_schema()["properties"]
    assert "rights" in properties and "rows" in properties
    assert "original_bytes" not in properties and "fingerprint" not in properties
