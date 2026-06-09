from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import src.datamodel_workflow.routes.ontology as ontology_routes


@pytest.mark.asyncio
async def test_persist_merged_snippet_updates_and_verifies_tbox(monkeypatch):
    persisted = SimpleNamespace(mongo_id="ontology-id", tbox="edited turtle")
    update_ontology = AsyncMock(return_value=True)
    get_ontology = AsyncMock(return_value=persisted)
    monkeypatch.setattr(ontology_routes.ontologies, "update_ontology", update_ontology)
    monkeypatch.setattr(
        ontology_routes.ontologies,
        "get_ontology_by_id_and_version",
        get_ontology,
    )
    updates = {"annotations": [{"annotations_collection_id": "annotation-id"}]}

    result = await ontology_routes._persist_merged_snippet(
        regest_id="10100004",
        version="1.15.0",
        edited_snippet_turtle="edited turtle",
        updates=updates,
    )

    assert result is persisted
    update_ontology.assert_awaited_once_with(
        "10100004",
        "1.15.0",
        {
            "annotations": [{"annotations_collection_id": "annotation-id"}],
            "tbox": "edited turtle",
        },
    )
    get_ontology.assert_awaited_once_with("10100004", "1.15.0")
    assert "tbox" not in updates


@pytest.mark.asyncio
async def test_persist_merged_snippet_rejects_unverified_write(monkeypatch):
    monkeypatch.setattr(
        ontology_routes.ontologies,
        "update_ontology",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        ontology_routes.ontologies,
        "get_ontology_by_id_and_version",
        AsyncMock(return_value=SimpleNamespace(tbox="old turtle")),
    )

    result = await ontology_routes._persist_merged_snippet(
        regest_id="10100004",
        version="1.15.0",
        edited_snippet_turtle="edited turtle",
        updates={},
    )

    assert result is None
