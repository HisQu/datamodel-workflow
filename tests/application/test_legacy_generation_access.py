"""Configured thread projects cannot submit legacy installation-key work."""

from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from src.datamodel_workflow.application_settings import ApplicationSettings
from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from src.datamodel_workflow.datamodel_snapshots.models import ModuleRequest, SourceRequest
from src.datamodel_workflow.routes import e2e, ner, ontology


@pytest.fixture
def client() -> TestClient:
    source = SourceRequest("owner/model", "commit", "a" * 40, "core.ttl")
    settings = ApplicationSettings(
        snapshot_catalog=SnapshotCatalog(
            root_module_ids=("core",),
            modules=(ModuleRequest("core", "https://example.org/core", source),),
        )
    )
    app = FastAPI()
    app.include_router(ner.create_ner_router(settings=settings))
    app.include_router(e2e.create_e2e_router(settings=settings))
    app.include_router(
        ontology.create_ontology_router(
            schedule_progress_update=lambda *_: None, settings=settings
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reader"}
    return TestClient(app)


CASES = (
    (
        "/api/ner/generate",
        {"regest_ids": ["10100003"], "guideline_version": "1.0.0", "model": "test"},
    ),
    (
        "/api/ontology/generate",
        {
            "regest_id": "10100003", "version": "1.0.0", "ontology_version": "1.0.0",
            "user_input": "Extract", "model_name": "test",
        },
    ),
    (
        "/api/workflow/e2e/run",
        {
            "regest_id": "10100003",
            "annotation": {"model": "test", "guideline_version": "1.0.0"},
            "ontology": {
                "version": "1.0.0", "ontology_version": "1.0.0",
                "user_input": "Extract", "model_name": "test",
            },
        },
    ),
)


@pytest.mark.parametrize("path,base", CASES)
def test_real_provider_rejected_before_branch_io(client, monkeypatch, path, base):
    branch = AsyncMock()
    monkeypatch.setattr(ontology.branch_storage, "resolve_branch_context", branch)
    request = dict(base)
    if path == "/api/ner/generate":
        request.update(provider="google", model="gemini-2.5-pro")
    elif path == "/api/ontology/generate":
        request.update(provider="google", model_name="gemini-2.5-pro")
    else:
        request["ontology"] = {
            **request["ontology"], "provider": "google", "model_name": "gemini-2.5-pro",
        }

    response = client.post(path, json=request)

    assert response.status_code == 409
    assert "owned connection" in response.json()["detail"]
    branch.assert_not_awaited()


@pytest.mark.parametrize("path,payload", CASES)
def test_all_test_stages_pass_guard(client, monkeypatch, path, payload):
    branch = AsyncMock(side_effect=HTTPException(418, "mock path reached"))
    monkeypatch.setattr(ontology.branch_storage, "resolve_branch_context", branch)

    response = client.post(path, json=payload)

    assert response.status_code == 418
    branch.assert_awaited_once()


def test_real_annotation_stage_rejected_even_with_mock_ontology(client, monkeypatch):
    branch = AsyncMock()
    monkeypatch.setattr(ontology.branch_storage, "resolve_branch_context", branch)
    request = dict(CASES[2][1])
    request["annotation"] = {
        "model": "gemini-2.5-pro", "provider": "google", "guideline_version": "1.0.0",
    }

    response = client.post(CASES[2][0], json=request)

    assert response.status_code == 409
    branch.assert_not_awaited()


def test_skipped_annotation_stage_does_not_require_mock_provider(client, monkeypatch):
    branch = AsyncMock(side_effect=HTTPException(418, "mock path reached"))
    monkeypatch.setattr(ontology.branch_storage, "resolve_branch_context", branch)
    request = dict(CASES[2][1])
    request["annotation"] = {
        "model": "gemini-2.5-pro", "provider": "google", "guideline_version": "1.0.0",
    }
    request["ontology"] = {**request["ontology"], "include_annotations": False}

    response = client.post(CASES[2][0], json=request)

    assert response.status_code == 418
    branch.assert_awaited_once()
