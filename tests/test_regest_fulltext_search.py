import asyncio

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

    calls = {}

    async def _fake_count_regests_by_fulltext(*_args, scoring_option):
        calls["count_scoring_option"] = scoring_option
        return 1

    async def _fake_get_regests_by_fulltext(
        _parsed_query, page, page_size, *, scoring_option
    ):
        calls["get_scoring_option"] = scoring_option
        return [{"id": "5555", "score": 12.3}]

    monkeypatch.setattr(regests_module.rg_raw, "count_regests_by_fulltext", _fake_count_regests_by_fulltext)
    monkeypatch.setattr(regests_module.rg_raw, "get_regests_by_fulltext", _fake_get_regests_by_fulltext)

    client = _build_test_client()
    response = client.get(
        "/api/regests/fulltext/bocholdia?page=1&page_size=20&scoring_option=Bm+25"
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["results"] == [{"id": "5555", "type": "ontology", "score": 12.3}]
    assert calls == {"count_scoring_option": "Bm_25", "get_scoring_option": "Bm_25"}


def test_fulltext_search_falls_back_to_annotated_when_no_ontology_and_type_not_explicit(monkeypatch):
    _configure_branch_collections(
        monkeypatch,
        raw_docs=[],
        annotated_docs=[{"regest_id": "7777"}],
        ontology_docs=[],
    )

    async def _fake_count_regests_by_fulltext(*_args, scoring_option):
        return 1

    async def _fake_get_regests_by_fulltext(
        _parsed_query, page, page_size, *, scoring_option
    ):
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

    async def _fake_count_regests_by_fulltext(*_args, scoring_option):
        return 25

    async def _fake_get_regests_by_fulltext(
        _parsed_query, page, page_size, *, scoring_option
    ):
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


def test_fulltext_routes_share_annotation_label_parameters(monkeypatch):
    _configure_branch_collections(monkeypatch)

    async def _fake_count_regests_by_fulltext(*_args, scoring_option):
        return 0

    async def _fake_get_regests_by_fulltext(
        _parsed_query, _page, _page_size, *, scoring_option
    ):
        return []

    monkeypatch.setattr(
        regests_module.rg_raw,
        "count_regests_by_fulltext",
        _fake_count_regests_by_fulltext,
    )
    monkeypatch.setattr(
        regests_module.rg_raw,
        "get_regests_by_fulltext",
        _fake_get_regests_by_fulltext,
    )

    client = _build_test_client()
    response = client.get("/api/regests/fulltext/person")

    assert response.status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    expected_parameters = {
        "header_annotation_labels",
        "subentry_annotation_labels",
        "scoring_option",
    }
    for path in (
        "/api/regests/fulltext/{query}",
        "/api/regests/fulltext-with-annotation/{query}",
    ):
        parameters = paths[path]["get"]["parameters"]
        assert expected_parameters <= {
            parameter["name"] for parameter in parameters
        }


def test_fulltext_search_with_annotation_uses_selected_label_endpoint(monkeypatch):
    _configure_branch_collections(monkeypatch)
    calls = {}

    async def _unexpected_count_regests_by_fulltext(_parsed_query):
        raise AssertionError(
            "Annotation search total should come from the annotation results."
        )

    async def _fake_get_regests_with_annotations(
        context,
        parsed_query,
        header_labels,
        subentry_labels,
        page,
        page_size,
        *,
        scoring_option,
    ):
        calls["args"] = (
            context.branch_slug,
            header_labels,
            subentry_labels,
            page,
            page_size,
        )
        return [{"id": "5555", "score": 7.5}], 4

    monkeypatch.setattr(
        regests_module.rg_raw,
        "count_regests_by_fulltext",
        _unexpected_count_regests_by_fulltext,
    )
    monkeypatch.setattr(
        branch_storage,
        "get_regests_with_annotations",
        _fake_get_regests_with_annotations,
    )

    client = _build_test_client()
    response = client.get(
        "/api/regests/fulltext-with-annotation/person"
        "?page_size=1"
        "&header_annotation_labels=Person"
        "&header_annotation_labels=Place"
        "&subentry_annotation_labels=Event"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 4
    assert response.json()["has_next"] is True
    assert response.json()["results"] == [
        {"id": "5555", "type": "raw", "score": 7.5}
    ]
    assert calls["args"] == ("main", ["Person", "Place"], ["Event"], 1, 1)

    parameters = client.get("/openapi.json").json()["paths"][
        "/api/regests/fulltext-with-annotation/{query}"
    ]["get"]["parameters"]
    assert {parameter["name"] for parameter in parameters} >= {
        "header_annotation_labels",
        "subentry_annotation_labels",
        "scoring_option",
    }


def test_fulltext_search_with_specific_annotation_values(monkeypatch):
    _configure_branch_collections(monkeypatch)
    calls = {}

    async def _fake_get_regests_with_specific_annotations(
        context,
        parsed_query,
        header_labels,
        header_values,
        subentry_labels,
        subentry_values,
        page,
        page_size,
        scoring_option,
    ):
        calls["args"] = (
            context.branch_slug,
            parsed_query,
            header_labels,
            header_values,
            subentry_labels,
            subentry_values,
            page,
            page_size,
            scoring_option,
        )
        return [{"id": "5555", "score": 7.5}], 1

    monkeypatch.setattr(
        branch_storage,
        "get_regests_with_specific_annotations",
        _fake_get_regests_with_specific_annotations,
    )

    response = _build_test_client().get(
        "/api/regests/fulltext-with-annotation/johannes"
        "?specific_header_labels=Person"
        "&specific_header_values=Johannes"
        "&specific_subentry_labels=Event"
        "&specific_subentry_values=Battle"
        "&page=1&page_size=5&scoring_option=Bm_25"
    )

    assert response.status_code == 200
    assert response.json()["results"] == [
        {"id": "5555", "type": "raw", "score": 7.5}
    ]
    assert calls["args"][0] == "main"
    assert calls["args"][2:] == (
        ["Person"],
        ["Johannes"],
        ["Event"],
        ["Battle"],
        1,
        5,
        "Bm_25",
    )


def test_branch_storage_calls_mongo_specific_annotation_search(monkeypatch):
    calls = {}

    async def _fake_specific_annotation_search(*args):
        calls["args"] = args
        return [{"id": "5555", "score": 7.5}], 1

    monkeypatch.setattr(
        branch_storage.mongo_ontologies,
        "specific_annotation_search",
        _fake_specific_annotation_search,
        raising=False,
    )
    context = branch_storage.build_branch_context("main")
    query = {"text": "Johannes"}

    result = asyncio.run(
        branch_storage.get_regests_with_specific_annotations(
            context,
            query,
            ["Person"],
            ["Johannes"],
            ["Event"],
            ["Battle"],
            2,
            10,
            "Bm_25",
        )
    )

    assert result == ([{"id": "5555", "score": 7.5}], 1)
    assert calls["args"] == (
        context,
        query,
        ["Person"],
        ["Johannes"],
        ["Event"],
        ["Battle"],
        2,
        10,
        "Bm_25",
    )


def test_fulltext_search_with_annotation_accepts_empty_query(monkeypatch):
    _configure_branch_collections(monkeypatch)
    calls = {}

    async def _fake_get_regests_with_annotations(
        _context,
        parsed_query,
        header_labels,
        subentry_labels,
        _page,
        _page_size,
        _scoring_option,
    ):
        calls["args"] = (parsed_query, header_labels, subentry_labels)
        return [{"id": "5555", "score": 7.5}], 1

    monkeypatch.setattr(
        branch_storage,
        "get_regests_with_annotations",
        _fake_get_regests_with_annotations,
    )

    client = _build_test_client()
    response = client.get(
        "/api/regests/fulltext-with-annotation"
        "?header_annotation_labels=Person"
    )

    assert response.status_code == 200
    assert response.json()["results"] == [
        {"id": "5555", "type": "raw", "score": 7.5}
    ]
    assert calls["args"] == (None, ["Person"], [])


def test_fulltext_search_rejects_empty_query_without_annotation_labels(monkeypatch):
    _configure_branch_collections(monkeypatch)

    client = _build_test_client()
    response = client.get("/api/regests/fulltext-with-annotation")

    assert response.status_code == 400


def test_get_regests_with_annotations_returns_total_from_single_search(monkeypatch):
    captured = {}
    matches = [
        {"id": "1001", "score": 9.0},
        {"id": "1002", "score": 8.0},
        {"id": "1003", "score": 7.0},
        {"id": "1004", "score": 6.0},
    ]

    async def _fake_get_regests_with_annotations(
        context,
        query,
        header_labels,
        subentry_labels,
        *,
        page,
        page_size,
        scoring_option,
    ):
        captured["call"] = (
            context,
            query,
            header_labels,
            subentry_labels,
            page,
            page_size,
            scoring_option,
        )
        offset = (page - 1) * page_size
        return matches[offset : offset + page_size], len(matches)

    monkeypatch.setattr(
        branch_storage.mongo_ontologies,
        "get_regests_with_annotations",
        _fake_get_regests_with_annotations,
    )
    context = branch_storage.build_branch_context("research")

    data, total = asyncio.run(
        branch_storage.get_regests_with_annotations(
            context,
            {"type": "phrase", "value": "example"},
            ["Person"],
            ["Place"],
            page=2,
            page_size=2,
        )
    )

    assert data == matches[2:4]
    assert total == 4
    assert captured["call"][0].branch_slug == "research"
    assert captured["call"][1] == {"type": "phrase", "value": "example"}
    assert captured["call"][2:4] == (["Person"], ["Place"])
    assert captured["call"][4:6] == (2, 2)
    assert captured["call"][6] == "constant"


def test_fulltext_search_second_page_returns_remaining_results_and_total_count(monkeypatch):
    _configure_branch_collections(monkeypatch)

    async def _fake_count_regests_by_fulltext(*_args, scoring_option):
        return 25

    async def _fake_get_regests_by_fulltext(
        _parsed_query, page, page_size, *, scoring_option
    ):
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


def test_typed_fulltext_search_filters_before_pagination_and_recounts(monkeypatch):
    _configure_branch_collections(
        monkeypatch,
        annotated_docs=[{"regest_id": "9003"}],
    )
    captured = {}

    class _SearchCollection(_FakeCollection):
        async def aggregate(self, pipeline):
            captured["pipeline"] = pipeline
            return _FakeCursor(
                [
                    {
                        "results": [{"id": "9003", "score": 8.2}],
                        "total": [{"total": 3}],
                    }
                ]
            )

    search_collection = _SearchCollection([])

    async def _fake_get_collection(_db_name, collection_name):
        if collection_name == "RG_raw":
            return search_collection
        if collection_name == "annotations__main":
            return _FakeCollection([{"regest_id": "9003"}])
        return _FakeCollection([])

    monkeypatch.setattr(regests_module, "get_collection", _fake_get_collection)

    response = _build_test_client().get(
        "/api/regests/fulltext/bocholdia"
        "?page=2&page_size=2&known_total=18864&regest_type=annotated"
    )

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "page": 2,
        "page_size": 2,
        "total": 3,
        "has_next": False,
        "results": [{"id": "9003", "type": "annotated", "score": 8.2}],
    }

    pipeline = captured["pipeline"]
    lookup_index = next(
        index for index, stage in enumerate(pipeline) if "$lookup" in stage
    )
    match_index = next(
        index for index, stage in enumerate(pipeline) if "$match" in stage
    )
    facet_index = next(
        index for index, stage in enumerate(pipeline) if "$facet" in stage
    )
    assert lookup_index < match_index < facet_index
    assert pipeline[facet_index]["$facet"]["results"] == [
        {"$skip": 2},
        {"$limit": 2},
    ]


def test_annotation_types_are_loaded_from_selected_branch_collection(monkeypatch):
    requested_collection_names = []
    distinct_fields = []

    class _AnnotationCollection:
        async def distinct(self, field):
            distinct_fields.append(field)
            if field == "header_entities.type":
                return ["Person", "Person", None, "  ", "Place"]
            return ["Event", "Person"]

    async def _fake_resolve_branch(branch):
        assert branch == "research"
        return type(
            "BranchContext",
            (),
            {"annotation_collection": "annotations__research"},
        )()

    async def _fake_get_collection(_db_name, collection_name):
        requested_collection_names.append(collection_name)
        return _AnnotationCollection()

    monkeypatch.setattr(
        regests_module.branch_storage,
        "resolve_branch_context",
        _fake_resolve_branch,
    )
    monkeypatch.setattr(regests_module, "get_collection", _fake_get_collection)

    response = _build_test_client().get(
        "/api/regests/annotation-types?branch=research"
    )

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "header_entities": ["Person", "Place"],
        "subentry_entities": ["Event", "Person"],
    }
    assert requested_collection_names == ["annotations__research"]
    assert set(distinct_fields) == {
        "header_entities.type",
        "subentry_entities.type",
    }


def test_fulltext_ontology_search_returns_paginated_results(monkeypatch):
    branch_context = branch_storage.build_branch_context("main")
    calls = {}

    async def _fake_resolve_branch_context(branch):
        calls["branch"] = branch
        return branch_context

    async def _fake_count_ontology_by_fulltext(
        context, query, *, scoring_option
    ):
        calls["count"] = (context, query, scoring_option)
        return 3

    async def _fake_get_ontology_by_fulltext(
        context, query, page, page_size, *, scoring_option
    ):
        calls["get"] = (context, query, page, page_size, scoring_option)
        return [
            {"regest_id": "9001", "score": 9.1},
            {"regest_id": "9002", "score": 8.9},
        ]

    monkeypatch.setattr(
        branch_storage, "resolve_branch_context", _fake_resolve_branch_context
    )
    monkeypatch.setattr(
        branch_storage, "count_ontology_by_fulltext", _fake_count_ontology_by_fulltext
    )
    monkeypatch.setattr(
        branch_storage, "get_ontology_by_fulltext", _fake_get_ontology_by_fulltext
    )

    response = _build_test_client().get(
        "/api/get/fulltextontology/bocholdia?page=1&page_size=2&branch=main&scoring_option=Bm+25"
    )

    assert response.status_code == 200
    assert calls == {
        "branch": "main",
        "count": (branch_context, {"type": "phrase", "value": "bocholdia"}, "Bm_25"),
        "get": (
            branch_context,
            {"type": "phrase", "value": "bocholdia"},
            1,
            2,
            "Bm_25",
        ),
    }
    assert response.json() == {
        "success": True,
        "page": 1,
        "page_size": 2,
        "total": 3,
        "has_next": True,
        "results": [
            {"id": "9001", "type": "ontology", "score": 9.1},
            {"id": "9002", "type": "ontology", "score": 8.9},
        ],
    }


def test_fulltext_ontology_search_second_page_reuses_known_total(monkeypatch):
    branch_context = branch_storage.build_branch_context("main")
    calls = {}

    async def _fake_resolve_branch_context(_branch):
        return branch_context

    async def _unexpected_count(_context, _query, *, scoring_option):
        calls["count"] = True
        return 99

    async def _fake_get_ontology_by_fulltext(
        context, query, page, page_size, *, scoring_option
    ):
        calls["get"] = (context, query, page, page_size, scoring_option)
        return [{"regest_id": "9003", "score": 8.2}]

    monkeypatch.setattr(
        branch_storage, "resolve_branch_context", _fake_resolve_branch_context
    )
    monkeypatch.setattr(branch_storage, "count_ontology_by_fulltext", _unexpected_count)
    monkeypatch.setattr(
        branch_storage, "get_ontology_by_fulltext", _fake_get_ontology_by_fulltext
    )

    response = _build_test_client().get(
        "/api/get/fulltextontology/bocholdia?page=2&page_size=2&known_total=3"
    )

    assert response.status_code == 200
    assert calls == {
        "get": (
            branch_context,
            {"type": "phrase", "value": "bocholdia"},
            2,
            2,
            "constant",
        )
    }
    assert response.json() == {
        "success": True,
        "page": 2,
        "page_size": 2,
        "total": 3,
        "has_next": False,
        "results": [{"id": "9003", "type": "ontology", "score": 8.2}],
    }


def test_branch_storage_forwards_ontology_fulltext_functions(monkeypatch):
    context = branch_storage.build_branch_context("main")
    query = {"type": "phrase", "value": "bocholdia"}
    calls = {}

    async def _fake_get_ontology_by_fulltext(
        _context, actual_query, page, page_size, *, scoring_option
    ):
        calls["get"] = (actual_query, page, page_size, scoring_option)
        return [{"regest_id": "9001", "score": 9.1}]

    async def _fake_count_ontology_by_fulltext(
        _context, actual_query, *, scoring_option
    ):
        calls["count"] = (actual_query, scoring_option)
        return 1

    monkeypatch.setattr(
        branch_storage.mongo_ontologies,
        "get_ontology_by_fulltext",
        _fake_get_ontology_by_fulltext,
    )
    monkeypatch.setattr(
        branch_storage.mongo_ontologies,
        "count_ontology_by_fulltext",
        _fake_count_ontology_by_fulltext,
    )

    results = asyncio.run(
        branch_storage.get_ontology_by_fulltext(
            context, query, 2, 10, scoring_option="Bm_25"
        )
    )
    total = asyncio.run(
        branch_storage.count_ontology_by_fulltext(
            context, query, scoring_option="Bm_25"
        )
    )

    assert calls == {
        "get": (query, 2, 10, "Bm_25"),
        "count": (query, "Bm_25"),
    }
    assert results == [{"regest_id": "9001", "score": 9.1}]
    assert total == 1
