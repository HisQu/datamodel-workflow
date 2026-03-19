from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_authorized_user
from src.datamodel_workflow.i18n import t as _t
from src.datamodel_workflow.routes.regests import create_regests_router
from src.datamodel_workflow.routes import regests as regests_module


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

    async def _fake_get_annotations(_regest_id):
        return [annotation]

    monkeypatch.setattr(regests_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw)
    monkeypatch.setattr(
        regests_module.annotated,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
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


def test_get_single_regest_ontology_payload_falls_back_when_annotation_not_linked(monkeypatch):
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

    async def _fake_get_annotations(_regest_id):
        return [annotation]

    async def _fake_get_ontology_by_regest_id(_regest_id):
        return [ontology]

    monkeypatch.setattr(regests_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw)
    monkeypatch.setattr(
        regests_module.annotated,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )
    monkeypatch.setattr(
        regests_module.ontologies,
        "get_ontology_by_regest_id",
        _fake_get_ontology_by_regest_id,
    )

    client = _build_test_client()
    response = client.get("/api/regest/10206519/1.5.8", params={"regest_type": "ontology"})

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

    async def _boom_annotations(_regest_id):
        raise RuntimeError("annotation read failed")

    monkeypatch.setattr(regests_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw)
    monkeypatch.setattr(
        regests_module.annotated,
        "get_annotated_regests_by_regest_id",
        _boom_annotations,
    )

    client = _build_test_client()
    response = client.get("/api/regest/10206519", headers={"accept-language": "en"})

    assert response.status_code == 500
    assert response.json()["detail"] == _t("common.internal_server_error", locale="en")


def test_get_regests_metadata_returns_500_when_collection_read_fails(monkeypatch):
    async def _boom_get_collection(*_args, **_kwargs):
        raise RuntimeError("db unavailable")

    monkeypatch.setattr(regests_module, "get_collection", _boom_get_collection)

    client = _build_test_client()
    response = client.get(
        "/api/regests/metadata",
        params={"page": 1, "page_size": 50, "regest_type": "raw", "sort_by": "id"},
        headers={"accept-language": "en"},
    )

    assert response.status_code == 500
    assert response.json()["detail"] == _t("common.internal_server_error", locale="en")
