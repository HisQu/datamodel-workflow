from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow import branch_storage
from src.datamodel_workflow.auth import get_authorized_user, get_current_user
from src.datamodel_workflow.routes import regests as regests_module
from src.datamodel_workflow.routes.regests import create_regests_router


class _FakeCursor:
    def __init__(self, docs):
        self._docs = docs

    async def to_list(self, length=None):
        return self._docs


class _FakeCollection:
    def __init__(self, docs):
        self.docs = docs

    async def aggregate(self, pipeline):
        return _FakeCursor(self.docs)

    def find(self, query, projection=None):
        return _FakeCursor(self.docs)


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


def _configure_branch_collections(monkeypatch, *, raw_docs=None, annotated_docs=None, ontology_docs=None):
    monkeypatch.setattr(branch_storage, "BASE_ANNOTATION_COLLECTION", "annotations")
    monkeypatch.setattr(branch_storage, "BASE_ONTOLOGY_COLLECTION", "ontologies")

    raw_collection = _FakeCollection(raw_docs or [])
    annotated_collection = _FakeCollection(annotated_docs or [])
    ontology_collection = _FakeCollection(ontology_docs or [])

    async def _fake_get_collection(_db_name, collection_name):
        if collection_name == "annotations__main":
            return annotated_collection
        if collection_name == "ontologies__main":
            return ontology_collection
        return raw_collection

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    monkeypatch.setattr(regests_module, "get_collection", _fake_get_collection)
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )


def test_metadata_all_type_returns_mixed_types_grouped_by_regest_id(monkeypatch):
    _configure_branch_collections(
        monkeypatch,
        raw_docs=[{"id": "1001"}, {"id": "1002"}, {"id": "1004"}],
        annotated_docs=[
            {"regest_id": "1001", "version": "2.0.0", "generation_placeholder": False},
            {"regest_id": "1002", "version": "1.5.0", "generation_placeholder": False},
            {"regest_id": "1003", "version": "3.2.0", "generation_placeholder": False},
        ],
        ontology_docs=[
            {"regest_id": "1001", "version": "3.0.0", "linked_annotations": [{"version": "2.0.0"}]},
            {"regest_id": "1004", "version": "2.1.0", "linked_annotations": [{"version": "1.0.0"}]},
        ],
    )

    client = _build_test_client()
    response = client.get(
        "/api/regests/metadata",
        params={"page": 1, "page_size": 50, "regest_type": "all", "sort_by": "id"},
    )

    assert response.status_code == 200
    payload = response.json()
    ids = [item["id"] for item in payload["items"]]
    types = {item["type"] for item in payload["items"]}

    assert ids == [
        "1001",
        "1001",
        "1001",
        "1002",
        "1002",
        "1003",
        "1004",
        "1004",
    ]
    assert types == {"raw", "annotated", "ontology"}


def test_metadata_version_sort_puts_latest_versions_first_for_same_regest(monkeypatch):
    _configure_branch_collections(
        monkeypatch,
        raw_docs=[{"id": "2001"}],
        annotated_docs=[
            {"regest_id": "2001", "version": "1.0.0", "generation_placeholder": False},
            {"regest_id": "2001", "version": "2.4.0", "generation_placeholder": False},
        ],
        ontology_docs=[
            {"regest_id": "2001", "version": "3.2.1", "linked_annotations": [{"version": "2.4.0"}]},
        ],
    )

    client = _build_test_client()
    response = client.get(
        "/api/regests/metadata",
        params={"page": 1, "page_size": 50, "regest_type": "all", "sort_by": "version"},
    )

    assert response.status_code == 200
    payload = response.json()
    ordered_versions = [item["version"] for item in payload["items"] if item["id"] == "2001"]

    assert ordered_versions == ["3.2.1", "2.4.0", "1.0.0", None]
