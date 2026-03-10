from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import src.datamodel_workflow.app as app_module


@pytest.mark.asyncio
async def test_get_single_regest_returns_annotated_payload_after_accept_flow(monkeypatch):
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

    monkeypatch.setattr(app_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw)
    monkeypatch.setattr(
        app_module.annotated,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )

    result = await app_module.get_single_regest(
        regest_id="10206519",
        version=None,
        ontology_version=None,
        annotation_version=None,
        regest_type=None,
        current_user={"_id": "user-1"},
    )

    assert result["success"] is True
    assert result["type"] == "annotated"
    assert result["data"]["header"]["entities"] == annotation.header_entities
    assert result["data"]["subentries"][1]["entities"] == [
        {"type": "Ort", "value": "Rom"}
    ]


@pytest.mark.asyncio
async def test_get_single_regest_ontology_payload_falls_back_when_annotation_not_linked(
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

    async def _fake_get_annotations(_regest_id):
        return [annotation]

    async def _fake_get_ontology_by_regest_id(_regest_id):
        return [ontology]

    monkeypatch.setattr(app_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw)
    monkeypatch.setattr(
        app_module.annotated,
        "get_annotated_regests_by_regest_id",
        _fake_get_annotations,
    )
    monkeypatch.setattr(
        app_module.ontologies,
        "get_ontology_by_regest_id",
        _fake_get_ontology_by_regest_id,
    )

    result = await app_module.get_single_regest(
        regest_id="10206519",
        version="1.5.8",
        ontology_version=None,
        annotation_version=None,
        regest_type="ontology",
        current_user={"_id": "user-1"},
    )

    assert result["success"] is True
    assert result["type"] == "ontology"
    assert result["data"]["header"]["entities"] == annotation.header_entities
    assert result["data"]["annotation_guideline_delta"]["version"] == "1.5.8"
    assert result["data"]["ontology"]["version"] == "1.5.8"


@pytest.mark.asyncio
async def test_get_single_regest_does_not_close_shared_mongo_client_on_error(monkeypatch):
    raw_regest = SimpleNamespace(header="Header text", subentries=[])
    close_called = {"value": False}

    async def _fake_get_raw(_regest_id):
        return raw_regest

    async def _boom_annotations(_regest_id):
        raise RuntimeError("annotation read failed")

    async def _fake_close_client():
        close_called["value"] = True

    monkeypatch.setattr(app_module.rg_raw, "get_regest_raw_by_regest_id", _fake_get_raw)
    monkeypatch.setattr(
        app_module.annotated,
        "get_annotated_regests_by_regest_id",
        _boom_annotations,
    )
    monkeypatch.setattr(
        app_module,
        "close_mongo_client",
        _fake_close_client,
        raising=False,
    )

    with pytest.raises(HTTPException) as exc_info:
        await app_module.get_single_regest(
            regest_id="10206519",
            version=None,
            ontology_version=None,
            annotation_version=None,
            regest_type=None,
            current_user={"_id": "user-1"},
        )

    assert exc_info.value.status_code == 500
    assert close_called["value"] is False


@pytest.mark.asyncio
async def test_get_regests_metadata_does_not_close_shared_mongo_client_on_error(monkeypatch):
    close_called = {"value": False}

    async def _boom_get_collection(*_args, **_kwargs):
        raise RuntimeError("db unavailable")

    async def _fake_close_client():
        close_called["value"] = True

    monkeypatch.setattr(app_module, "get_collection", _boom_get_collection)
    monkeypatch.setattr(
        app_module,
        "close_mongo_client",
        _fake_close_client,
        raising=False,
    )

    with pytest.raises(HTTPException) as exc_info:
        await app_module.get_regests_metadata(
            page=1,
            page_size=50,
            regest_type="raw",
            sort_by="id",
            current_user={"_id": "user-1"},
        )

    assert exc_info.value.status_code == 500
    assert close_called["value"] is False
