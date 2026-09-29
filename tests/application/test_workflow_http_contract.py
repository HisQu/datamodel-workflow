"""Retired direct-generation HTTP routes do not shadow retained workflows."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.routes import e2e, ner, ontology


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(ner.create_ner_router())
    app.include_router(e2e.create_e2e_router())
    app.include_router(ontology.create_ontology_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reader"}
    return TestClient(app)


@pytest.mark.parametrize("method,path", [
    ("post", "/api/ontology/generate"),
    ("post", "/api/ontology/generate_test"),
    ("post", "/api/ontology/prompt-preview"),
    ("get", "/api/ontology/context-mode-capabilities"),
    ("get", "/api/ontology/progress/session-a"),
])
def test_retired_ontology_session_routes_are_absent(client, method: str, path: str) -> None:
    response = getattr(client, method)(path)
    assert response.status_code == 404


def test_historical_ontology_review_and_synchronous_e2e_remain_registered(client) -> None:
    paths = client.app.openapi()["paths"]
    assert "/api/ontology/review" in paths
    assert "/api/ontology/merge-review" in paths
    assert "/api/workflow/e2e/run" in paths
