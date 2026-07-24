from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.i18n import t as _t
from src.datamodel_workflow.routes.regests import create_regests_router
from src.datamodel_workflow.routes import regests as regests_module
from src.datamodel_workflow import branch_storage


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
    return TestClient(app)


def test_get_single_regest_returns_annotated_payload_after_accept_flow(monkeypatch):
    raw_regest = SimpleNamespace(
        header="Header text",
        subentries=["Subentry one", "Subentry two"],
    )
    annotation = SimpleNamespace(
        version="1.5.8",
        header_entities=[{"type": "Person", "value": "Test"}],
        subentry_entities=[{"type": "Ort", "value": "Rom", "subentry_index": 0}],
        ontology=None,
    )

    async def _fake_get_raw(_regest_id):
        return raw_regest

    async def _fake_get_annotations(_branch_context, _regest_id):
        return [annotation]

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    monkeypatch.setattr(
        regests_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )

    client = _build_test_client()
    response = client.get("/api/regest/10206519")

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["type"] == "annotated"
    assert payload["data"]["header"]["entities"] == annotation.header_entities
    assert payload["data"]["subentries"]["1"]["entities"] == [
        {"type": "Ort", "value": "Rom"}
    ]


def test_get_single_regest_returns_404_for_missing_explicit_annotation(monkeypatch):
    raw_regest = SimpleNamespace(
        header="Header text",
        subentries=["Subentry one"],
    )

    async def _fake_get_raw(_regest_id):
        return raw_regest

    async def _fake_get_annotations(_branch_context, _regest_id):
        return []

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    monkeypatch.setattr(
        regests_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )

    client = _build_test_client()
    response = client.get(
        "/api/regest/10206519/1.5.8",
        params={"regest_type": "annotated"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == _t(
        "regest.version_not_found",
        version="1.5.8",
        regest_id="10206519",
    )


def test_get_single_regest_ontology_payload_falls_back_when_annotation_not_linked(
    monkeypatch,
):
    raw_regest = SimpleNamespace(
        header="Header text",
        subentries=["Subentry one"],
    )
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

    async def _fake_get_raw(_regest_id):
        return raw_regest

    async def _fake_get_annotations(_branch_context, _regest_id):
        return [annotation]

    async def _fake_get_ontology_by_regest_id(_branch_context, _regest_id):
        return [ontology]

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    monkeypatch.setattr(
        regests_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "get_ontology_by_regest_id",
        _fake_get_ontology_by_regest_id,
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )

    client = _build_test_client()
    response = client.get(
        "/api/regest/10206519/1.5.8", params={"regest_type": "ontology"}
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["type"] == "ontology"
    assert payload["data"]["header"]["entities"] == annotation.header_entities
    assert payload["data"]["annotation_guideline_delta"]["version"] == "1.5.8"
    assert payload["data"]["ontology"]["version"] == "1.5.8"


def test_get_single_regest_returns_500_when_annotation_read_fails(monkeypatch):
    raw_regest = SimpleNamespace(header="Header text", subentries=[])

    async def _fake_get_raw(_regest_id):
        return raw_regest

    async def _boom_annotations(_branch_context, _regest_id):
        raise RuntimeError("annotation read failed")

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    monkeypatch.setattr(
        regests_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "get_annotated_regests_by_regest_id",
        _boom_annotations,
    )
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )

    client = _build_test_client()
    response = client.get("/api/regest/10206519", headers={"accept-language": "en"})

    assert response.status_code == 500
    assert response.json()["detail"] == _t("common.internal_server_error", locale="en")


def test_get_regests_metadata_returns_500_when_collection_read_fails(monkeypatch):
    async def _boom_get_collection(*_args, **_kwargs):
        raise RuntimeError("db unavailable")

    async def _fake_resolve_branch(_branch):
        return branch_storage.build_branch_context("main")

    monkeypatch.setattr(regests_module, "get_collection", _boom_get_collection)
    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )

    client = _build_test_client()
    response = client.get(
        "/api/regests/metadata",
        params={"page": 1, "page_size": 50, "regest_type": "raw", "sort_by": "id"},
        headers={"accept-language": "en"},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == _t("common.internal_server_error", locale="en")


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

    monkeypatch.setattr(regests_module, "get_collection", _fake_get_collection)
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

    monkeypatch.setattr(regests_module, "get_collection", _fake_get_collection)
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
    assert "ontologies__analysis" in seen_collections
