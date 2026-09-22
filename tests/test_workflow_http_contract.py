"""Temporary legacy HTTP contracts; inbox replacements may intentionally revise them.

Protect user scope and terminal outcomes independently of the eventual UI design.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.routes import e2e, events, ner, ontology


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
