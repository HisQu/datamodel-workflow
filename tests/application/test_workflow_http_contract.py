"""Retired direct-generation HTTP routes do not shadow retained workflows."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes import ner, ontology


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(ner.create_ner_router())
    app.include_router(ontology.create_ontology_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reader"}
    return TestClient(app)


@pytest.mark.parametrize(
    "method,path",
    [
        ("post", "/api/ner/generate"),
        ("get", "/api/ner/progress/session-a"),
        ("post", "/api/ontology/generate"),
        ("post", "/api/ontology/generate_test"),
        ("post", "/api/ontology/prompt-preview"),
        ("get", "/api/ontology/context-mode-capabilities"),
        ("get", "/api/ontology/progress/session-a"),
    ],
)
def test_retired_generation_routes_are_absent(client, method: str, path: str) -> None:
    response = getattr(client, method)(path)
    assert response.status_code == 404


def test_historical_ontology_review_remains_registered_after_generation_retirement(
    client,
) -> None:
    paths = client.app.openapi()["paths"]
    assert "/api/ontology/review" not in paths
    assert "/api/ontology/accept" not in paths
    assert "/api/ontology/merge-decisions/debug" not in paths
    assert "/api/github_ontology/manifest" in paths
    assert "/api/github_ontology/file-manifest" not in paths
    assert "/api/github_ontology/files/by-ref" in paths
    assert "/api/github_ontology/refs" not in paths
    assert "/api/github_ontology/files/{tag}" not in paths
    assert "/api/ontology/merge-review" in paths
    assert "/api/ontology/workspace-diagnostics" not in paths
