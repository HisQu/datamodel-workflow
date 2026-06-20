from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import src.datamodel_workflow.routes.ontology as ontology_routes


@pytest.mark.asyncio
async def test_persist_ontology_tbox_updates_and_verifies_tbox(monkeypatch):
    persisted = SimpleNamespace(mongo_id="ontology-id", tbox="edited turtle")
    update_ontology = AsyncMock(return_value=True)
    get_ontology = AsyncMock(return_value=persisted)
    monkeypatch.setattr(
        ontology_routes.branch_storage, "update_ontology", update_ontology
    )
    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "get_ontology_by_id_and_version",
        get_ontology,
    )
    updates = {"annotations": [{"annotations_collection_id": "annotation-id"}]}
    branch_context = ontology_routes.branch_storage.build_branch_context("main")

    result = await ontology_routes._persist_ontology_tbox(
        branch_context=branch_context,
        regest_id="10100004",
        version="1.15.0",
        tbox="edited turtle",
        updates=updates,
    )

    assert result is persisted
    update_ontology.assert_awaited_once_with(
        branch_context,
        "10100004",
        "1.15.0",
        {
            "annotations": [{"annotations_collection_id": "annotation-id"}],
            "tbox": "edited turtle",
        },
    )
    get_ontology.assert_awaited_once_with(branch_context, "10100004", "1.15.0")
    assert "tbox" not in updates


@pytest.mark.asyncio
async def test_persist_ontology_tbox_rejects_unverified_write(monkeypatch):
    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "update_ontology",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "get_ontology_by_id_and_version",
        AsyncMock(return_value=SimpleNamespace(tbox="old turtle")),
    )
    branch_context = ontology_routes.branch_storage.build_branch_context("main")

    result = await ontology_routes._persist_ontology_tbox(
        branch_context=branch_context,
        regest_id="10100004",
        version="1.15.0",
        tbox="edited turtle",
        updates={},
    )

    assert result is None
