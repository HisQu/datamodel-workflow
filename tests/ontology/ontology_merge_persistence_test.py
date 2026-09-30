from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import datamodel_workflow.routes.ontology_review as ontology_routes


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["tbox", "abox"])
async def test_persist_ontology_updates_writes_graph_and_loads_result(monkeypatch, field):
    persisted = SimpleNamespace(mongo_id="ontology-id", **{field: "edited turtle"})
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
    updates = {
        "annotations": [{"annotations_collection_id": "annotation-id"}],
        field: "edited turtle",
    }
    branch_context = ontology_routes.branch_storage.build_branch_context("main")

    result = await ontology_routes._persist_ontology_updates(
        branch_context=branch_context,
        regest_id="10100004",
        lookup_version="1.15.0",
        updates=updates,
    )

    assert result is persisted
    update_ontology.assert_awaited_once_with(
        branch_context,
        "10100004",
        "1.15.0",
        {
            "annotations": [{"annotations_collection_id": "annotation-id"}],
            field: "edited turtle",
        },
    )
    get_ontology.assert_awaited_once_with(branch_context, "10100004", "1.15.0")
    assert updates[field] == "edited turtle"


@pytest.mark.asyncio
async def test_persist_ontology_updates_can_verify_changed_version(monkeypatch):
    persisted = SimpleNamespace(
        mongo_id="ontology-id",
        version="1.15.1",
        tbox="edited tbox",
        abox="edited abox",
    )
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
    branch_context = ontology_routes.branch_storage.build_branch_context("main")

    result = await ontology_routes._persist_ontology_updates(
        branch_context=branch_context,
        regest_id="10100004",
        lookup_version="1.15.0",
        updates={
            "version": "1.15.1",
            "tbox": "edited tbox",
            "abox": "edited abox",
        },
    )

    assert result is persisted
    update_ontology.assert_awaited_once_with(
        branch_context,
        "10100004",
        "1.15.0",
        {
            "version": "1.15.1",
            "tbox": "edited tbox",
            "abox": "edited abox",
        },
    )
    get_ontology.assert_awaited_once_with(branch_context, "10100004", "1.15.1")
