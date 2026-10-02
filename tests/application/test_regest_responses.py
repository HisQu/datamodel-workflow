"""Record exports keep source fields while excluding unrelated stored state."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from bson import ObjectId
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.runtime import records
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes import regests


def test_regest_export_returns_explicit_documents_with_bson_identity(monkeypatch):
    raw_id, annotation_id, ontology_id = ObjectId(), ObjectId(), ObjectId()
    documents = {
        "raw": [
            {
                "_id": raw_id,
                "id": "123",
                "header": "Header",
                "subentries": ["Source"],
                "credentials": "PRIVATE-EXTRA",
            }
        ],
        "annotations__main": [
            {
                "_id": annotation_id,
                "regest_id": "123",
                "version": "1.0.0",
                "header_entities": [
                    {
                        "type": "Person",
                        "value": "Header",
                        "provider_token": "PRIVATE-EXTRA",
                    }
                ],
                "subentry_entities": [],
                "internal_state": "PRIVATE-EXTRA",
            }
        ],
        "ontologies__main": [
            {
                "_id": ontology_id,
                "regest_id": "123",
                "version": "1.0.0",
                "tbox": "TBox",
                "abox": "ABox",
                "dependency": {"ner_commit": "a" * 40, "api_key": "PRIVATE-EXTRA"},
                "credentials": "PRIVATE-EXTRA",
            }
        ],
    }

    async def collection(_database, name):
        result = Mock()
        result.find.return_value = SimpleNamespace(
            to_list=AsyncMock(return_value=documents[name])
        )
        return result

    monkeypatch.setattr(records, "get_collection", collection)
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("main")),
    )
    app = FastAPI()
    app.include_router(
        regests.create_regests_router(
            db_name="test",
            raw_collection_name="raw",
            annotated_collection_name="annotations",
            ontology_collection_name="ontologies",
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "reader"}
    with TestClient(app) as client:
        response = client.post(
            "/api/regests/export", json={"regest_ids": ["123", "456"]}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["requested_count"] == 2 and data["found_count"] == 1
    assert data["missing_regest_ids"] == ["456"]
    item = data["items"][0]
    assert item["raw"] == {
        "_id": str(raw_id),
        "id": "123",
        "header": "Header",
        "subentries": ["Source"],
    }
    assert item["annotations"][0]["header_entities"] == [
        {"type": "Person", "value": "Header"}
    ]
    assert item["ontologies"][0]["dependency"] == {"ner_commit": "a" * 40}
    assert data["items"][1] == {
        "regest_id": "456",
        "raw": None,
        "annotations": [],
        "ontologies": [],
    }
    assert "PRIVATE-EXTRA" not in response.text
