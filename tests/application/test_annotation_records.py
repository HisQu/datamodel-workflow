"""Retained annotation reads expose exact spans and safe storage failures."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_root_user,
    get_authorized_user,
)
from datamodel_workflow.routes import ner
from datamodel_workflow.runtime import records


@pytest.fixture
def editor(monkeypatch):
    app = FastAPI()
    app.include_router(ner.create_ner_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    app.dependency_overrides[get_authorized_root_user] = lambda: {"_id": "root"}
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("analysis")),
    )
    return TestClient(app)


def annotation():
    return SimpleNamespace(
        regest_id="123",
        version="1.0.0",
        mongo_id="annotation-id",
        header_entities=[{"type": "Person", "value": "Alice"}],
        subentry_entities=[{"type": "Place", "value": "Rome", "subentry_index": 1}],
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
        dependency=None,
    )


def test_annotation_review_preserves_spans(editor, monkeypatch):
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regest_by_id_and_version",
        AsyncMock(return_value=annotation()),
    )
    monkeypatch.setattr(
        records,
        "read_raw",
        AsyncMock(return_value=SimpleNamespace(header="Alice", subentries=["Rome"])),
    )
    response = editor.post(
        "/api/ner/review",
        json={"regest_id": "123", "version": "1.0.0", "branch": "analysis"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["header_entities"][0]["start"] == 0
    assert data["subentry_entities"][0]["subentry_index"] == 0


def test_annotation_storage_outage_has_no_adapter_details(editor, monkeypatch):
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(side_effect=PyMongoError("PRIVATE-DATABASE-DETAIL")),
    )
    response = editor.get("/api/ner/versions/123?branch=analysis")
    assert response.status_code == 503
    assert "PRIVATE-DATABASE-DETAIL" not in response.text
