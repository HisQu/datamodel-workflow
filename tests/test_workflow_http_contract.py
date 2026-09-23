"""Temporary legacy HTTP contracts; inbox replacements may intentionally revise them.

Protect user scope and terminal outcomes independently of the eventual UI design.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, Mock
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.routes import e2e, events, ner, ontology
from src.datamodel_workflow.auth import get_current_user


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(ner.create_ner_router())
    app.include_router(e2e.create_e2e_router())
    app.include_router(
        ontology.create_ontology_router(schedule_progress_update=lambda *_: None)
    )
    app.include_router(events.create_workflow_events_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reader"}
    with TestClient(app) as http:
        yield http


@pytest.fixture(params=[("ner", ner), ("ontology", ontology), ("workflow/e2e", e2e)])
def progress_route(request):
    return request.param


def test_progress_scopes_lookup_and_preserves_terminal_outcome(
    client, progress_route, monkeypatch
):
    prefix, module = progress_route
    terminal = {"success": True, "message": "Ready for review"}
    lookup = AsyncMock(
        return_value={"step": "complete", "percent": 1.0, "result": terminal}
    )
    monkeypatch.setattr(module, "get_progress", lookup)
    monkeypatch.setattr(
        module, "warn_if_terminal_event_missing_for_completed_progress", AsyncMock()
    )

    response = client.get(f"/api/{prefix}/progress/session-a")

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["step"] == "complete"
    assert payload["percent"] == 1.0
    assert payload["result"]["success"] is True
    assert payload["result"]["message"] == terminal["message"]
    lookup.assert_awaited_once_with(session_id="session-a", owner_user_id="reader")


def test_missing_progress_does_not_expose_another_users_result(
    client, progress_route, monkeypatch
):
    prefix, module = progress_route
    lookup = AsyncMock(return_value=None)
    monkeypatch.setattr(module, "get_progress", lookup)

    response = client.get(f"/api/{prefix}/progress/private-session")

    assert response.status_code == 200  # Existing transport convention only.
    assert response.json()["success"] is False
    assert response.json().get("result") is None
    lookup.assert_awaited_once_with(
        session_id="private-session", owner_user_id="reader"
    )


def test_progress_requires_authentication_before_storage(
    client, progress_route, monkeypatch
):
    prefix, module = progress_route
    lookup = AsyncMock()
    monkeypatch.setattr(module, "get_progress", lookup)
    client.app.dependency_overrides.clear()

    response = client.get(f"/api/{prefix}/progress/session-a")

    assert response.status_code == 401
    lookup.assert_not_awaited()


@pytest.mark.parametrize("found,status", [(True, 200), (False, 404)])
def test_event_ack_is_owner_scoped(client, monkeypatch, found, status):
    acknowledge = AsyncMock(return_value=found)
    monkeypatch.setattr(events, "acknowledge_workflow_event", acknowledge)

    response = client.post("/api/workflow/events/ack", json={"event_id": "event-a"})

    assert response.status_code == status
    acknowledge.assert_awaited_once_with(owner_user_id="reader", event_id="event-a")
    if found:
        assert response.json() == {"success": True, "event_id": "event-a"}


def test_conflicting_generation_identity_fails_before_branch_lookup(client, monkeypatch):
    lookup = AsyncMock()
    monkeypatch.setattr(ontology.branch_storage, "resolve_branch_context", lookup)

    response = client.post(
        "/api/ontology/generate",
        json={
            "regest_id": "10100001",
            "version": "1.0.0",
            "branch": "main",
            "ontology_identity": {"branch": "research", "version": "1.0.0"},
            "user_input": "Identify the named person",
        },
    )

    assert response.status_code == 422
    lookup.assert_not_awaited()


@pytest.mark.parametrize("path,payload", [
    ("/api/ner/generate", {
        "model": "shared-id", "guideline_version": "1.0.0", "regest_ids": ["10100003"],
    }),
    ("/api/ontology/generate", {
        "model_name": "shared-id", "regest_id": "10100003", "version": "1.0.0",
        "ontology_version": "1.0.0", "user_input": "Extract",
    }),
    ("/api/ontology/prompt-preview", {
        "model_name": "shared-id", "regest_id": "10100003",
        "ontology_version": "1.0.0", "user_input": "Extract",
    }),
    ("/api/workflow/e2e/run", {
        "regest_id": "10100003",
        "annotation": {"model": "shared-id", "guideline_version": "1.0.0"},
        "ontology": {"version": "1.0.0", "ontology_version": "1.0.0", "user_input": "Extract"},
    }),
])
def test_ambiguous_model_is_rejected_before_branch_or_placeholder_io(client, monkeypatch, path, payload):
    branch_lookup = AsyncMock()
    monkeypatch.setattr(ontology.branch_storage, "resolve_branch_context", branch_lookup)
    placeholder = AsyncMock()
    monkeypatch.setattr(ontology, "create_placeholder_ontology", placeholder)
    response = client.post(path, json=payload)
    assert response.status_code == 422
    branch_lookup.assert_not_awaited()
    placeholder.assert_not_awaited()


def test_context_query_requires_provider_before_ontology_fetch(client, monkeypatch):
    client.app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    branch_lookup = AsyncMock()
    monkeypatch.setattr(ontology.branch_storage, "resolve_branch_context", branch_lookup)
    response = client.get(
        "/api/ontology/context-mode-capabilities",
        params={"model_name": "shared-id", "ontology_version": "1.0.0"},
    )
    assert response.status_code == 422
    branch_lookup.assert_not_awaited()


def test_context_query_forwards_provider_and_preserves_unknown_limit(client, monkeypatch):
    client.app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    monkeypatch.setattr(
        ontology.branch_storage, "resolve_branch_context",
        AsyncMock(return_value=SimpleNamespace(branch_slug="main")),
    )
    monkeypatch.setattr(ontology, "_get_processed_ontology_content", lambda *a, **k: "")
    capabilities = AsyncMock(return_value=(None, "unknown"))
    monkeypatch.setattr(ontology, "get_model_context_window", capabilities)
    monkeypatch.setattr(ontology, "_resolve_context_mode_policy", lambda **_: {
        "can_use_full_ontology": False,
        "estimated_ontology_tokens": 0,
        "threshold_tokens": 0,
        "context_window_tokens": None,
        "context_window_source": "unknown",
        "token_count_source": "unknown",
        "context_exceeded": False,
        "show_overflow_warning": False,
        "overflow_warning_message": None,
    })
    response = client.get(
        "/api/ontology/context-mode-capabilities",
        params={"model_name": "shared-id", "provider": "google", "ontology_version": "1.0.0"},
    )
    assert response.status_code == 200
    assert response.json()["provider"] == "google"
    assert response.json()["context_window_tokens"] is None
    capabilities.assert_awaited_once_with("shared-id", provider="google", prefer_live=True)


def test_ontology_generate_test_pair_dispatches_to_existing_mock_before_placeholder(client, monkeypatch):
    from src.datamodel_workflow.mock_ontology_generation import build_mock_ontology_generated_data

    mock_builder = Mock(wraps=build_mock_ontology_generated_data)
    monkeypatch.setattr(ontology, "build_mock_ontology_generated_data", mock_builder)
    monkeypatch.setattr(
        ontology.branch_storage, "resolve_branch_context",
        AsyncMock(return_value=SimpleNamespace(branch_slug="main")),
    )
    monkeypatch.setattr(ontology, "validate_regest_and_optional_annotation", AsyncMock(
        side_effect=HTTPException(status_code=418, detail="stopped before local write"),
    ))
    placeholder = AsyncMock()
    worker = AsyncMock()
    monkeypatch.setattr(ontology, "create_placeholder_ontology", placeholder)
    monkeypatch.setattr(ontology, "submit_ontology_generation", worker)
    response = client.post("/api/ontology/generate", json={
        "regest_id": "99990001", "version": "9.9.9001", "user_input": "Test",
        "ontology_version": "1.0.0",
        "model_name": "test", "provider": "test", "include_annotations": False,
    })
    assert response.status_code == 418
    mock_builder.assert_called_once_with(regest_id="99990001", version="9.9.9001")
    placeholder.assert_not_awaited()
    worker.assert_not_awaited()
