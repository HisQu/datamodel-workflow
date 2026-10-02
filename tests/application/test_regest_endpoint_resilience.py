from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_user,
    get_current_user,
)
from datamodel_workflow.routes.regests import create_regests_router
from datamodel_workflow.routes import regests as regests_module
from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.runtime import records


def _build_test_client() -> TestClient:
    app = FastAPI()
    app.include_router(
        create_regests_router(
            db_name="UserData",
            raw_collection_name="RG_raw",
            annotated_collection_name="annotations",
            ontology_collection_name="ontologies",
        )
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "user-1"}
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "user-1",
        "permission_level": 0,
    }
    return TestClient(app)


@pytest.mark.parametrize(
    "path, params, subentries, expected_type",
    [
        ("/api/regest/10206519", {}, ["Subentry one", "Subentry two"], "annotated"),
        (
            "/api/regest/10206519/1.5.8",
            {"regest_type": "ontology"},
            ["Subentry one"],
            "ontology",
        ),
    ],
    ids=("accepted-annotation", "unlinked-ontology"),
)
def test_get_single_regest_preserves_annotations_and_unlinked_ontology_fallback(
    monkeypatch, path, params, subentries, expected_type
):
    annotation = SimpleNamespace(
        version="1.5.8",
        header_entities=[{"type": "Person", "value": "Test"}],
        subentry_entities=[{"type": "Ort", "value": "Rom", "subentry_index": 0}],
        ontology=None,
    )
    ontology = SimpleNamespace(
        mongo_id="ontology-id-1",
        version="1.5.8",
        explanation="exp",
        tbox="tbox",
        abox="abox",
    )
    monkeypatch.setattr(
        records.rg_raw,
        "get_regest_raw_by_regest_id",
        AsyncMock(
            return_value=SimpleNamespace(header="Header text", subentries=subentries)
        ),
    )
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(return_value=[annotation]),
    )
    monkeypatch.setattr(
        branch_storage, "get_ontology_by_regest_id", AsyncMock(return_value=[ontology])
    )
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("main")),
    )
    response = _build_test_client().get(path, params=params)
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["type"] == expected_type
    assert payload["data"]["header"]["entities"] == annotation.header_entities
    assert payload["data"]["subentries"]["1"]["entities"] == [
        {"type": "Ort", "value": "Rom"}
    ]
    if expected_type == "ontology":
        assert payload["data"]["annotation_guideline_delta"]["version"] == "1.5.8"
        assert payload["data"]["ontology"]["version"] == "1.5.8"


@pytest.mark.parametrize(
    "target, operation, path, params, message",
    [
        (
            branch_storage,
            "get_annotated_regests_by_regest_id",
            "/api/regest/10206519",
            {},
            "annotation read failed",
        ),
        (
            records,
            "get_collection",
            "/api/regests/metadata",
            {"page": 1, "page_size": 50, "regest_type": "raw", "sort_by": "id"},
            "db unavailable",
        ),
    ],
    ids=("annotation-read", "metadata-collection"),
)
def test_regest_read_faults_keep_correlated_private_diagnostics(
    monkeypatch, caplog, target, operation, path, params, message
):
    monkeypatch.setattr(
        records.rg_raw,
        "get_regest_raw_by_regest_id",
        AsyncMock(return_value=SimpleNamespace(header="Header text", subentries=[])),
    )
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("main")),
    )
    monkeypatch.setattr(target, operation, AsyncMock(side_effect=RuntimeError(message)))
    response = _build_test_client().get(
        path, params=params, headers={"accept-language": "en"}
    )
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "internal_error"
    assert response.json()["detail"]["error_id"] in caplog.text
    assert message not in response.text + caplog.text


def test_get_regests_metadata_applies_regest_id_filter_for_ontology(monkeypatch):
    monkeypatch.setattr(branch_storage, "BASE_ANNOTATION_COLLECTION", "annotations")
    monkeypatch.setattr(branch_storage, "BASE_ONTOLOGY_COLLECTION", "ontologies")

    class _FakeCursor:
        def __init__(self, docs):
            self._docs = docs

        async def to_list(self, length=None):
            return self._docs

    class _FakeCollection:
        def __init__(self, docs):
            self.docs = docs
            self.last_pipeline = None
            self.last_count_query = None

        async def aggregate(self, pipeline):
            self.last_pipeline = pipeline
            return _FakeCursor(self.docs)

        async def count_documents(self, query):
            self.last_count_query = query
            return len(self.docs)

    ont_collection = _FakeCollection(
        [
            {
                "regest_id": "10206519",
                "version": "1.2.3",
                "linked_annotations": [{"version": "1.2.3"}],
                "generation_placeholder": False,
            }
        ]
    )
    default_collection = _FakeCollection([])

    async def _fake_get_collection(_db_name, collection_name):
        if collection_name == "ontologies__main":
            return ont_collection
        return default_collection

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    monkeypatch.setattr(records, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )

    client = _build_test_client()
    response = client.get(
        "/api/regests/metadata",
        params={
            "page": 1,
            "page_size": 50,
            "regest_type": "ontology",
            "regest_id": "10206519",
            "sort_by": "version",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["items"] == [
        {
            "id": "10206519",
            "type": "ontology",
            "version": "1.2.3",
            "linked_annotations": [{"version": "1.2.3"}],
            "generation_placeholder": False,
        }
    ]
    assert ont_collection.last_pipeline[0] == {"$match": {"regest_id": "10206519"}}
    assert ont_collection.last_count_query == {"regest_id": "10206519"}


def test_get_regests_metadata_uses_branch_specific_collections(monkeypatch):
    monkeypatch.setattr(branch_storage, "BASE_ANNOTATION_COLLECTION", "annotations")
    monkeypatch.setattr(branch_storage, "BASE_ONTOLOGY_COLLECTION", "ontologies")

    class _FakeCursor:
        def __init__(self, docs):
            self._docs = docs

        async def to_list(self, length=None):
            return self._docs

    class _FakeCollection:
        def __init__(self, docs=None):
            self.docs = docs or []
            self.last_pipeline = None

        async def aggregate(self, pipeline):
            self.last_pipeline = pipeline
            return _FakeCursor(self.docs)

        async def count_documents(self, _query):
            return len(self.docs)

    seen_collections = []
    ann_collection = _FakeCollection([{"regest_id": "10206519", "version": "0.1.0"}])
    default_collection = _FakeCollection([])

    async def _fake_get_collection(_db_name, collection_name):
        seen_collections.append(collection_name)
        if collection_name == "annotations__analysis":
            return ann_collection
        return default_collection

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context(_branch)

    monkeypatch.setattr(records, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )

    client = _build_test_client()
    response = client.get(
        "/api/regests/metadata",
        params={
            "branch": "analysis",
            "page": 1,
            "page_size": 50,
            "regest_type": "annotated",
        },
    )

    assert response.status_code == 200
    assert "annotations__analysis" in seen_collections
    assert "ontologies__analysis" not in seen_collections


@pytest.mark.parametrize(
    "method, path, operation, payload",
    [
        ("get", "/api/regest/123", "read_raw", None),
        ("get", "/api/regests/random", "random_record", None),
        ("get", "/api/regests/neighbors/123", "neighbors", None),
        ("get", "/api/regests/metadata", "metadata_page", None),
        ("post", "/api/regests/export", "export_documents", {"regest_ids": ["123"]}),
    ],
)
def test_record_storage_failures_use_runtime_error_group(
    monkeypatch, method, path, operation, payload
):
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("main")),
    )
    monkeypatch.setattr(
        records,
        operation,
        AsyncMock(side_effect=PyMongoError("PRIVATE-DATABASE-DETAIL")),
    )
    response = _build_test_client().request(method, path, json=payload)
    assert response.status_code == 503
    assert "PRIVATE-DATABASE-DETAIL" not in response.text
