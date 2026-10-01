from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

import datamodel_workflow.routes.ontology_review as ontology_routes
from datamodel_workflow.core.errors import InvalidRequest


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["tbox", "abox"])
async def test_persist_ontology_updates_writes_graph_and_loads_result(
    monkeypatch, field
):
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

    result = await ontology_routes.persist_ontology_updates(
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
async def test_persist_ontology_updates_rejects_version_changes():
    branch_context = ontology_routes.branch_storage.build_branch_context("main")

    with pytest.raises(InvalidRequest) as failure:
        await ontology_routes.persist_ontology_updates(
            branch_context=branch_context,
            regest_id="10100004",
            lookup_version="1.15.0",
            updates={"version": "1.15.1"},
        )
    assert failure.value.code == "ontology.version.immutable"


@pytest.mark.asyncio
async def test_publish_creates_a_new_ontology_version_without_updating_source(
    monkeypatch,
):
    source = SimpleNamespace(
        mongo_id="source-id",
        regest_id="10100004",
        model_dump=lambda **_: {
            "regest_id": "10100004",
            "ontology_name": "Ontology for Regest 10100004 v0.0.1",
            "explanation": "generated explanation",
            "tbox": "old tbox",
            "abox": "old abox",
            "creator_id": "user-id",
            "version": "0.0.1",
            "annotations": [{"annotations_collection_id": "old-annotation"}],
            "dependency": None,
            "type": "__GENERATION_PLACEHOLDER__",
            "value": "pending_or_stale",
        },
    )
    created = SimpleNamespace(mongo_id="published-id", version="0.0.2")
    add_ontology = AsyncMock(return_value="published-id")
    get_ontology = AsyncMock(return_value=created)
    update_ontology = AsyncMock()
    monkeypatch.setattr(ontology_routes.branch_storage, "add_ontology", add_ontology)
    monkeypatch.setattr(
        ontology_routes.branch_storage, "update_ontology", update_ontology
    )
    monkeypatch.setattr(
        ontology_routes.branch_storage,
        "get_ontology_by_id_and_version",
        get_ontology,
    )
    branch_context = ontology_routes.branch_storage.build_branch_context("main")

    result = await ontology_routes.create_published_ontology_version(
        branch_context=branch_context,
        source_ontology=source,
        published_version="0.0.2",
        tbox="new tbox",
        abox="new abox",
        annotations=[{"annotations_collection_id": "new-annotation"}],
    )

    assert result is created
    add_ontology.assert_awaited_once()
    _, ontology_data = add_ontology.await_args.args
    assert ontology_data.regest_id == "10100004"
    assert ontology_data.version == "0.0.2"
    assert ontology_data.ontology_name == "Ontology for Regest 10100004 v0.0.2"
    assert ontology_data.tbox == "new tbox"
    assert ontology_data.abox == "new abox"
    assert ontology_data.annotations[0].annotations_collection_id == "new-annotation"
    assert ontology_data.type is None
    assert ontology_data.value is None
    update_ontology.assert_not_awaited()
    get_ontology.assert_awaited_once_with(branch_context, "10100004", "0.0.2")
