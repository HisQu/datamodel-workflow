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


def test_fulltext_search_prefers_ontology_when_present_and_type_not_explicit(monkeypatch):
    _configure_branch_collections(
        monkeypatch,
        raw_docs=[],
        annotated_docs=[{"regest_id": "5555"}],
        ontology_docs=[{"regest_id": "5555"}],
    )

    async def _fake_count_regests_by_fulltext(_parsed_query):
        return 1

    async def _fake_get_regests_by_fulltext(_parsed_query, page, page_size):
        return [{"id": "5555", "score": 12.3}]

    monkeypatch.setattr(regests_module.rg_raw, "count_regests_by_fulltext", _fake_count_regests_by_fulltext)
    monkeypatch.setattr(regests_module.rg_raw, "get_regests_by_fulltext", _fake_get_regests_by_fulltext)

    client = _build_test_client()
    response = client.get("/api/regests/fulltext/bocholdia?page=1&page_size=20")

    assert response.status_code == 200
    payload = response.json()
    assert payload["results"] == [{"id": "5555", "type": "ontology", "score": 12.3}]


def test_fulltext_search_falls_back_to_annotated_when_no_ontology_and_type_not_explicit(monkeypatch):
    _configure_branch_collections(
        monkeypatch,
        raw_docs=[],
        annotated_docs=[{"regest_id": "7777"}],
        ontology_docs=[],
    )

    async def _fake_count_regests_by_fulltext(_parsed_query):
        return 1

    async def _fake_get_regests_by_fulltext(_parsed_query, page, page_size):
        return [{"id": "7777", "score": 8.7}]

    monkeypatch.setattr(regests_module.rg_raw, "count_regests_by_fulltext", _fake_count_regests_by_fulltext)
    monkeypatch.setattr(regests_module.rg_raw, "get_regests_by_fulltext", _fake_get_regests_by_fulltext)

    client = _build_test_client()
    response = client.get("/api/regests/fulltext/bocholdia?page=1&page_size=20")

    assert response.status_code == 200
    payload = response.json()
    assert payload["results"] == [{"id": "7777", "type": "annotated", "score": 8.7}]


def test_fulltext_search_returns_total_and_has_next_for_paginated_results(monkeypatch):
    _configure_branch_collections(monkeypatch)

    async def _fake_count_regests_by_fulltext(_parsed_query):
        return 25

    async def _fake_get_regests_by_fulltext(_parsed_query, page, page_size):
        base = [
            {"id": "9001", "score": 9.1},
            {"id": "9002", "score": 8.9},
            {"id": "9003", "score": 8.2},
        ]
        if page == 1:
            return base[:2]
        return base[2:]

    monkeypatch.setattr(regests_module.rg_raw, "count_regests_by_fulltext", _fake_count_regests_by_fulltext)
    monkeypatch.setattr(regests_module.rg_raw, "get_regests_by_fulltext", _fake_get_regests_by_fulltext)

    client = _build_test_client()
    response = client.get("/api/regests/fulltext/bocholdia?page=1&page_size=2")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 25
    assert payload["page"] == 1
    assert payload["page_size"] == 2
    assert payload["has_next"] is True
    assert len(payload["results"]) == 2


def test_fulltext_search_second_page_returns_remaining_results_and_total_count(monkeypatch):
    _configure_branch_collections(monkeypatch)

    async def _fake_count_regests_by_fulltext(_parsed_query):
        return 25

    async def _fake_get_regests_by_fulltext(_parsed_query, page, page_size):
        if page == 2:
            return [{"id": "9003", "score": 8.2}]
        return [{"id": "9001", "score": 9.1}, {"id": "9002", "score": 8.9}]

    monkeypatch.setattr(regests_module.rg_raw, "count_regests_by_fulltext", _fake_count_regests_by_fulltext)
    monkeypatch.setattr(regests_module.rg_raw, "get_regests_by_fulltext", _fake_get_regests_by_fulltext)

    client = _build_test_client()
    response = client.get("/api/regests/fulltext/bocholdia?page=2&page_size=2&known_total=25")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 25
    assert payload["page"] == 2
    assert payload["page_size"] == 2
    assert payload["results"] == [{"id": "9003", "type": "raw", "score": 8.2}]
    assert payload["has_next"] is True
