"""The retained editor can copy, review, accept and remove branch annotations."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_root_user,
    get_authorized_user,
)
from datamodel_workflow.generation_placeholders import is_generation_placeholder_entry
from datamodel_workflow.routes import ner
from datamodel_workflow.runtime import annotation_records, records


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


def test_copy_draft_is_a_placeholder_with_source_entities_and_no_ontology_link(
    editor, monkeypatch
):
    source = annotation()
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regest_by_id_and_version",
        AsyncMock(side_effect=[source, None]),
    )
    save = AsyncMock(return_value="draft-id")
    monkeypatch.setattr(branch_storage, "add_annotated_regest", save)
    response = editor.post(
        "/api/ner/copy-draft",
        json={
            "regest_id": "123",
            "source_version": "1.0.0",
            "target_version": "2.0.0",
            "branch": "analysis",
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["generation_placeholder"] is True
    assert data["source_version"] == "1.0.0" and data["version"] == "2.0.0"
    context, draft = save.await_args.args
    assert context.branch_slug == "analysis"
    assert draft.ontology is None
    assert draft.header_entities[0].value == "Alice"
    assert is_generation_placeholder_entry(draft)


def test_annotation_review_and_accept_preserve_spans_and_clear_placeholder(
    editor, monkeypatch
):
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
    update = AsyncMock(return_value=True)
    monkeypatch.setattr(branch_storage, "update_annotated_regest", update)
    response = editor.post(
        "/api/ner/accept",
        json={
            "regest_id": "123",
            "version": "1.0.0",
            "branch": "analysis",
            "header_entities": data["header_entities"],
            "subentry_entities": data["subentry_entities"],
        },
    )
    assert response.status_code == 200 and response.json() == {"success": True}
    context, regest_id, version, updates = update.await_args.args
    assert (context.branch_slug, regest_id, version) == ("analysis", "123", "1.0.0")
    assert updates["subentry_entities"][0]["subentry_index"] == 0
    assert updates["type"] is None and updates["value"] is None


@pytest.mark.parametrize("path", ["/api/ner/reject", "/api/ner/delete"])
@pytest.mark.parametrize("ontology_deleted", [True, False])
def test_removal_deletes_linked_ontologies_before_annotation(
    editor, monkeypatch, path, ontology_deleted
):
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regest_by_id_and_version",
        AsyncMock(return_value=annotation()),
    )
    collection = Mock()
    collection.find.return_value = SimpleNamespace(
        to_list=AsyncMock(return_value=[{"_id": "ontology-id"}])
    )
    monkeypatch.setattr(
        annotation_records, "get_collection", AsyncMock(return_value=collection)
    )
    events = []

    async def remove_ontology(context, ontology_id):
        events.append(("ontology", context.branch_slug, ontology_id))
        return ontology_deleted

    async def remove_annotation(context, regest_id, version):
        events.append(("annotation", context.branch_slug, regest_id, version))
        return True

    monkeypatch.setattr(branch_storage, "delete_ontology", remove_ontology)
    monkeypatch.setattr(branch_storage, "delete_annotated_regest", remove_annotation)
    response = editor.post(
        path, json={"regest_id": "123", "version": "1.0.0", "branch": "analysis"}
    )
    assert response.status_code == (200 if ontology_deleted else 400)
    assert events == [
        ("ontology", "analysis", "ontology-id"),
        *([("annotation", "analysis", "123", "1.0.0")] if ontology_deleted else []),
    ]
    collection.find.assert_called_once_with(
        {"annotations": {"$elemMatch": {"annotations_collection_id": "annotation-id"}}}
    )


def test_annotation_storage_outage_has_no_adapter_details(editor, monkeypatch):
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(side_effect=PyMongoError("PRIVATE-DATABASE-DETAIL")),
    )
    response = editor.get("/api/ner/versions/123?branch=analysis")
    assert response.status_code == 503
    assert "PRIVATE-DATABASE-DETAIL" not in response.text
