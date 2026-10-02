"""Retained viewer routes preserve selection, formatting and metadata query semantics."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.runtime import records
from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.routes import regests


@pytest.fixture
def viewer(monkeypatch):
    app = FastAPI()
    app.include_router(
        regests.create_regests_router(
            db_name="test",
            raw_collection_name="raw",
            annotated_collection_name="annotations",
            ontology_collection_name="ontologies",
        )
    )
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("analysis")),
    )
    monkeypatch.setattr(
        branch_storage, "get_annotated_regests_by_regest_id", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(
        records.rg_raw,
        "get_regest_raw_by_regest_id",
        AsyncMock(
            return_value=SimpleNamespace(
                header="Header",
                subentries=["First", "Second"],
            )
        ),
    )
    return TestClient(app)


def test_single_and_random_share_exact_raw_format_and_one_based_ordinals(
    viewer, monkeypatch
):
    cursor = Mock()
    cursor.sort.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.limit.return_value = cursor
    cursor.to_list = AsyncMock(return_value=[{"id": "r2"}])
    collection = Mock(count_documents=AsyncMock(return_value=2))
    collection.find.return_value = cursor
    monkeypatch.setattr(records, "get_collection", AsyncMock(return_value=collection))
    single = viewer.get("/api/regest/r2").json()
    response = viewer.get("/api/regests/random", params={"seed": 5})
    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "id": "r2",
        "ordinal_index": 2,
        "total_regests": 2,
        "seed": 5,
        "type": "raw",
        "data": single["data"],
    }
    assert single == {
        "success": True,
        "type": "raw",
        "data": {
            "full_text": "Header\nFirst\nSecond",
            "header": {"text": "Header", "entities": []},
            "subentries": {
                "1": {"text": "First", "entities": []},
                "2": {"text": "Second", "entities": []},
            },
        },
    }
    collection.find.assert_called_once_with({}, {"id": 1, "_id": 0})
    cursor.sort.assert_called_once_with("id", 1)
    cursor.skip.assert_called_once_with(1)
    cursor.limit.assert_called_once_with(1)


def annotation(version, ontology_id=None):
    return SimpleNamespace(
        version=version,
        header_entities=[{"type": "Person", "value": version}],
        subentry_entities=[],
        ontology=SimpleNamespace(ontology_collection_id=ontology_id)
        if ontology_id
        else None,
    )


@pytest.mark.parametrize(
    "annotations, expected_version",
    [
        pytest.param(
            [annotation("1.0.0"), annotation("2.0.0", "selected"), annotation("3.0.0")],
            "2.0.0",
            id="linked-id-before-version",
        ),
        pytest.param(
            [annotation("1.0.0"), annotation("3.0.0")],
            "1.0.0",
            id="same-version-fallback",
        ),
        pytest.param([annotation("3.0.0")], "3.0.0", id="last-annotation-fallback"),
        pytest.param([], None, id="ontology-without-annotation"),
    ],
)
def test_exact_ontology_selection_preserves_annotation_fallback_order(
    viewer,
    monkeypatch,
    annotations,
    expected_version,
):
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(return_value=annotations),
    )
    lookup = AsyncMock(
        return_value=[
            SimpleNamespace(
                mongo_id="selected",
                version="1.0.0",
                explanation="Selected",
                tbox="tbox",
                abox="abox",
            )
        ]
    )
    monkeypatch.setattr(branch_storage, "get_ontology_by_regest_id", lookup)
    linked_lookup = AsyncMock(
        side_effect=AssertionError("explicit ontology must stay selected")
    )
    monkeypatch.setattr(branch_storage, "get_ontology_by_mongo_id", linked_lookup)
    response = viewer.get(
        "/api/regest/r1/1.0.0", params={"regest_type": "ontology", "branch": "analysis"}
    )
    assert response.status_code == 200
    result = response.json()
    assert result["type"] == "ontology"
    assert result["data"]["ontology"]["version"] == "1.0.0"
    assert result["data"]["header"]["entities"] == (
        [{"type": "Person", "value": expected_version}] if expected_version else []
    )
    if expected_version:
        assert (
            result["data"]["annotation_guideline_delta"]["version"] == expected_version
        )
    else:
        assert "annotation_guideline_delta" not in result["data"]
    lookup.assert_awaited_once_with(
        branch_storage.build_branch_context("analysis"), "r1"
    )
    linked_lookup.assert_not_awaited()


@pytest.mark.parametrize(
    "params, expected_version",
    [
        ({"regest_type": "annotated"}, "1.0.0"),
        ({"regest_type": "unknown"}, "3.0.0"),
        ({}, "3.0.0"),
    ],
)
def test_annotation_selection_retains_exact_or_last_version_contract(
    viewer, monkeypatch, params, expected_version
):
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(return_value=[annotation("1.0.0"), annotation("3.0.0")]),
    )
    response = viewer.get("/api/regest/r1/1.0.0", params=params)
    assert response.status_code == 200
    assert (
        response.json()["data"]["annotation_guideline_delta"]["version"]
        == expected_version
    )


def test_two_versions_select_independently_and_missing_annotation_precedes_ontology_read(
    viewer, monkeypatch
):
    monkeypatch.setattr(
        branch_storage,
        "get_annotated_regests_by_regest_id",
        AsyncMock(return_value=[annotation("2.0.0", "unrelated")]),
    )
    lookup = AsyncMock(
        return_value=[
            SimpleNamespace(
                mongo_id="selected",
                version="1.0.0",
                explanation="Selected",
                tbox="tbox",
                abox="abox",
            )
        ]
    )
    monkeypatch.setattr(branch_storage, "get_ontology_by_regest_id", lookup)
    response = viewer.get("/api/regest/r1/1.0.0/2.0.0")
    assert response.status_code == 200
    assert response.json()["data"]["annotation_guideline_delta"]["version"] == "2.0.0"
    assert response.json()["data"]["ontology"]["version"] == "1.0.0"
    lookup.reset_mock()
    assert viewer.get("/api/regest/r1/1.0.0/9.0.0").status_code == 404
    lookup.assert_not_awaited()


@pytest.mark.parametrize("regest_id", [None, "r1"])
def test_raw_metadata_page_and_count_share_branch_exclusion_filter(
    viewer, monkeypatch, regest_id
):
    collection = Mock(
        aggregate=AsyncMock(
            side_effect=[
                SimpleNamespace(to_list=AsyncMock(return_value=[{"id": "r1"}])),
                SimpleNamespace(to_list=AsyncMock(return_value=[{"cnt": 1}])),
            ]
        )
    )
    monkeypatch.setattr(records, "get_collection", AsyncMock(return_value=collection))
    params = {"regest_type": "raw", "branch": "analysis", "page_size": 1}
    if regest_id:
        params["regest_id"] = regest_id
    response = viewer.get("/api/regests/metadata", params=params)
    assert response.status_code == 200
    assert response.json() == {
        "items": [{"id": "r1", "type": "raw", "version": None}],
        "total": 1,
        "page": 1,
        "page_size": 1,
        "has_next": False,
    }
    page, count = [call.args[0] for call in collection.aggregate.await_args_list]
    assert page[:-3] == count[:-1]
    assert page[-3:] == [{"$project": {"_id": 0, "id": 1}}, {"$skip": 0}, {"$limit": 1}]
    assert count[-1] == {"$count": "cnt"}
    exclusion = page[-4]
    assert exclusion == {"$match": {"anns": {"$size": 0}}}
    lookup = next(stage["$lookup"] for stage in page if "$lookup" in stage)
    assert lookup["from"] == "annotations__analysis"
    if regest_id:
        assert page[0] == {"$match": {"id": regest_id}}


@pytest.mark.parametrize(
    "regest_id, sort_by", [(None, "created_at"), ("r1", "version")]
)
def test_annotation_metadata_preserves_distinct_vs_version_row_count_and_sort(
    viewer,
    monkeypatch,
    regest_id,
    sort_by,
):
    page = SimpleNamespace(
        to_list=AsyncMock(return_value=[{"regest_id": "r1", "version": "2.0.0"}])
    )
    grouped = SimpleNamespace(to_list=AsyncMock(return_value=[{"_id": "r1"}]))
    collection = Mock(
        aggregate=AsyncMock(side_effect=[page, grouped]),
        count_documents=AsyncMock(return_value=2),
    )
    monkeypatch.setattr(records, "get_collection", AsyncMock(return_value=collection))
    params = {
        "regest_type": "annotated",
        "branch": "analysis",
        "page_size": 1,
        "sort_by": sort_by,
    }
    if regest_id:
        params["regest_id"] = regest_id
    response = viewer.get("/api/regests/metadata", params=params)
    assert response.status_code == 200
    assert response.json()["total"] == (2 if regest_id else 1)
    assert response.json()["has_next"] is bool(regest_id)
    query = {"ontology.ontology_collection_id": {"$exists": False}}
    pipeline = collection.aggregate.await_args_list[0].args[0]
    assert pipeline[-3:] == [
        {
            "$sort": {"created_at": -1}
            if sort_by == "created_at"
            else {"regest_id": 1, "version": -1}
        },
        {"$skip": 0},
        {"$limit": 1},
    ]
    if regest_id:
        query["regest_id"] = regest_id
        collection.count_documents.assert_awaited_once_with(query)
        assert collection.aggregate.await_count == 1
    else:
        collection.count_documents.assert_not_awaited()
        assert collection.aggregate.await_args_list[1].args[0] == [
            {"$match": query},
            {"$group": {"_id": "$regest_id"}},
        ]
    assert pipeline[0] == {"$match": query}
