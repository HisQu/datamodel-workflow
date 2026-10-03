"""Legacy endpoints publish explicit fields and structurally complete schemas."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient

from datamodel_workflow.runtime import ontology_branches as branch_storage
from datamodel_workflow.runtime import github as github_io
from datamodel_workflow.http_transport.auth_dependencies import (
    get_authorized_user,
    get_current_user,
)
from datamodel_workflow.datamodel.views.generated_data import OntologyGeneratedData
from datamodel_workflow.runtime.merge_debug import FileMergeDebugWriter
from datamodel_workflow.datamodel.merge.review import (
    build_merge_review,
    evaluate_and_apply_merge,
    get_target_ontology_context,
)
from datamodel_workflow.datamodel.views.generated_data import (
    build_generated_data_from_entry,
)
from datamodel_workflow.routes import (
    github_annotation,
    github_webhook,
    issues,
    ner,
    ontology,
    ontology_merge,
    regests,
)
from datamodel_workflow.routes.ontology_responses import OntologyViewerModel
from datamodel_workflow.runtime.ontology_viewer import build_ontology_viewer_model


@pytest.mark.parametrize("dynamic", [False, True])
def test_ontology_read_source_supports_direct_and_current_configuration(
    monkeypatch, dynamic
):
    from datamodel_workflow.projects.config import ProjectConfig, DatamodelSourceConfig
    from datamodel_workflow.runtime.settings.application import ApplicationSettings
    from datamodel_workflow.runtime.ontology_source import OntologyReadSource
    from datamodel_workflow.runtime import ontology_source

    calls = []

    def read_file(repo, path, **kwargs):
        calls.append((repo, path))
        return "@prefix : <https://example.org/> .", "a" * 40, "b" * 40

    monkeypatch.setattr(ontology_source, "read_github_file_at_ref", read_file)
    first = OntologyReadSource(
        ApplicationSettings(
            project=ProjectConfig(
                datamodel_source=DatamodelSourceConfig(
                    repository="first", raw_path="first.ttl"
                )
            )
        )
    )
    second = OntologyReadSource(
        ApplicationSettings(
            project=ProjectConfig(
                datamodel_source=DatamodelSourceConfig(
                    repository="second", raw_path="second.ttl"
                )
            )
        )
    )
    foreign = OntologyReadSource(
        ApplicationSettings(project=ProjectConfig(project_id="other"))
    )
    reader = AsyncMock(side_effect=[first, second, foreign])
    app = FastAPI()
    app.dependency_overrides[get_current_user] = lambda: {
        "_id": "reader",
        "permission_level": 1,
    }
    app.include_router(
        ontology.create_ontology_router(source=reader if dynamic else first)
    )
    with TestClient(app) as client:
        for expected in ("first", "second" if dynamic else "first"):
            response = client.get(
                "/api/github_ontology/files/by-ref",
                params={"ref_type": "branch", "ref_name": "main"},
            )
            assert response.status_code == 200
            assert response.json()["files"]["ttl_raw"]["path"] == f"{expected}.ttl"
            assert calls[-2][0] == expected
        if dynamic:
            calls.clear()
            assert (
                client.get(
                    "/api/github_ontology/files/by-ref",
                    params={"ref_type": "branch", "ref_name": "main"},
                ).status_code
                == 403
            )
            assert calls == []
            assert reader.await_count == 3
        else:
            reader.assert_not_awaited()


def test_all_retained_json_endpoints_declare_response_models():
    app = FastAPI()
    for router in [
        ner.create_ner_router(),
        ontology.create_ontology_router(),
        github_annotation.create_github_annotation_router(),
        issues.create_issue_router(),
        github_webhook.create_github_webhook_router(
            secret="test", repositories=frozenset(), source_factory=lambda: None
        ),
        regests.create_regests_router(
            db_name="test",
            raw_collection_name="raw",
            annotated_collection_name="annotations",
            ontology_collection_name="ontologies",
        ),
    ]:
        app.include_router(router)
    routes = [
        context.original_route
        for context in iter_route_contexts(app.routes)
        if isinstance(context.original_route, APIRoute)
    ]
    assert routes
    assert all(route.response_model is not None for route in routes)
    schema = app.openapi()
    for route in routes:
        for method in route.methods:
            response = schema["paths"][route.path][method.lower()]["responses"]["200"]
            assert response["content"]["application/json"]["schema"]


def test_viewer_dto_preserves_relations_and_localized_text_but_excludes_extra_fields():
    raw = build_ontology_viewer_model(
        ttl_content="""
        @prefix : <http://example.org/> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
        :Person a owl:Class ; rdfs:label "Person"@en .
        :Student a owl:Class ; rdfs:subClassOf :Person .
    """,
        branch="main",
        version="1.0.0",
    )
    expected = OntologyViewerModel.model_validate(raw).model_dump(mode="json")
    raw["source"]["credentials"] = "PRIVATE-EXTRA"
    raw["entitiesByType"]["classes"][0]["internal_state"] = "PRIVATE-EXTRA"
    actual = OntologyViewerModel.model_validate(raw).model_dump(mode="json")
    assert actual == expected
    assert "PRIVATE-EXTRA" not in str(actual)
    person = next(
        entity
        for entity in actual["entitiesByType"]["classes"]
        if entity["iri"].endswith("Person")
    )
    assert person["label"] == [{"value": "Person", "language": "en"}]
    assert person["children"] == ["http://example.org/Student"]


def test_annotation_labels_endpoint_excludes_unselected_provider_fields(monkeypatch):
    def labels(**kwargs):
        return {
            "labels": ["Person"],
            "content": "Person\n",
            "credentials": "PRIVATE-EXTRA",
            "source": {
                "repo": "owner/repo",
                "path": "labels.txt",
                "ref": "main",
                "ref_type": "branch",
                "provider_token": "PRIVATE-EXTRA",
            },
        }

    monkeypatch.setattr(
        github_annotation, "get_relevant_annotation_labels_from_github", labels
    )
    app = FastAPI()
    app.include_router(github_annotation.create_github_annotation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    with TestClient(app) as client:
        response = client.get("/api/github_annotation/labels")
    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "available": True,
        "labels": ["Person"],
        "content": "Person\n",
        "source": {
            "repo": "owner/repo",
            "path": "labels.txt",
            "ref": "main",
            "ref_type": "branch",
        },
    }


@pytest.mark.parametrize(
    "params, ref_type, ref_name",
    [
        ({}, "branch", "main"),
        ({"branch": "other", "version": "1.2.3"}, "tag", "other_v1.2.3"),
        ({"ref_type": "commit", "ref_name": "a" * 40}, "commit", "a" * 40),
    ],
)
def test_annotation_labels_endpoint_accepts_real_source_payload_and_preserves_receipts(
    monkeypatch, params, ref_type, ref_name
):
    calls = []

    def read_file(repo, path, *, ref_type, ref_name):
        calls.append((repo, path, ref_type, ref_name))
        return "Person Ort\nPerson\n", "a" * 40, "b" * 40

    monkeypatch.setattr(github_io, "read_github_file_at_ref", read_file)
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("other")),
    )
    app = FastAPI()
    app.include_router(github_annotation.create_github_annotation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reader"}
    with TestClient(app) as client:
        response = client.get("/api/github_annotation/labels", params=params)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "success": True,
        "available": True,
        "labels": ["Person", "Ort"],
        "content": "Person Ort\nPerson\n",
        "source": {
            "repo": f"{github_io.REPO_OWNER}/{github_io.ONTOLOGY_REPO_NAME}",
            "path": github_annotation.ANNOTATION_RELEVANT_LABELS_PATH,
            "ref": ref_name,
            "ref_type": ref_type,
            "commit_sha": "a" * 40,
            "blob_sha": "b" * 40,
            "sha": "b" * 40,
        },
    }
    assert calls == [
        (
            github_io.ONTOLOGY_REPO_NAME,
            github_annotation.ANNOTATION_RELEVANT_LABELS_PATH,
            ref_type,
            ref_name,
        )
    ]


def test_merge_review_endpoint_validates_real_nested_review_payload(monkeypatch):
    prefix = """@prefix : <http://example.org/> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"""
    generated = OntologyGeneratedData(
        tbox=prefix + ':Source a owl:Class ; rdfs:label "Person"@en .'
    )
    target = get_target_ontology_context(
        "1.0.0",
        content_loader=lambda _: (
            prefix + ':Target a owl:Class ; rdfs:label "Person"@en .'
        ),
    )
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("main")),
    )
    monkeypatch.setattr(
        branch_storage,
        "get_ontology_by_id_and_version",
        AsyncMock(return_value=SimpleNamespace()),
    )
    monkeypatch.setattr(
        ontology_merge, "build_generated_data_from_entry", lambda _: generated
    )
    monkeypatch.setattr(
        ontology_merge, "get_target_ontology_context", lambda *args, **kwargs: target
    )

    def review(**kwargs):
        result = build_merge_review(**kwargs)
        result["credentials"] = "PRIVATE-EXTRA"
        result["rows"][0]["source"]["internal_state"] = "PRIVATE-EXTRA"
        return result

    monkeypatch.setattr(ontology_merge, "build_merge_review", review)
    app = FastAPI()
    app.include_router(ontology_merge.create_ontology_merge_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    with TestClient(app) as client:
        response = client.post(
            "/api/ontology/merge-review",
            json={
                "regest_id": "r1",
                "version": "1.0.0",
                "target_ontology_version": "1.0.0",
            },
        )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["rows"][0]["source"]["iri"] == "http://example.org/Source"
    assert (
        data["rows"][0]["candidates"][0]["entity"]["iri"] == "http://example.org/Target"
    )
    assert "PRIVATE-EXTRA" not in response.text


def test_generated_ontology_token_report_keeps_public_metrics_and_omits_private_fields():
    expected_fallback = {
        "did_fallback": True,
        "applied": ["ranked context"],
        "dropped": ["old example"],
        "reference_original_tokens": 80,
        "reference_final_tokens": 30,
        "examples_original_tokens": 40,
        "examples_final_tokens": 10,
        "final_context_tokens": 40,
        "limit_tokens": 50,
    }
    data = build_generated_data_from_entry(
        {
            "promptTokenReport": {
                "credentials": "PRIVATE-EXTRA",
                "stage1": {
                    "provider_token": "PRIVATE-EXTRA",
                    "contextFallback": {
                        **expected_fallback,
                        "api_key": "PRIVATE-EXTRA",
                    },
                },
            },
            "ontologyContext": {"credentials": "PRIVATE-EXTRA"},
        }
    ).model_dump(mode="json", by_alias=True)
    assert data["promptTokenReport"] == {
        "stage1": {"contextFallback": expected_fallback}
    }
    assert "ontologyContext" not in data
    assert "PRIVATE-EXTRA" not in str(data)


@pytest.mark.parametrize(
    "parent_operation, expected_status", [("add", "applied"), ("reject", "conflicts")]
)
def test_merge_prepare_endpoint_preserves_both_real_result_variants(
    monkeypatch, tmp_path, parent_operation, expected_status
):
    prefix = """@prefix : <http://example.org/> .
        @prefix owl: <http://www.w3.org/2002/07/owl#> .
        @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"""
    snippet = (
        prefix
        + ':Parent a owl:Class ; rdfs:label "Parent"@en . :Child a owl:Class ; rdfs:label "Child"@en ; rdfs:subClassOf :Parent .'
    )
    target = get_target_ontology_context(
        "1.0.0",
        content_loader=lambda _: (
            prefix + ':Existing a owl:Class ; rdfs:label "Existing"@en .'
        ),
    )
    monkeypatch.setattr(
        branch_storage,
        "resolve_branch_context",
        AsyncMock(return_value=branch_storage.build_branch_context("main")),
    )
    monkeypatch.setattr(
        branch_storage,
        "get_ontology_by_id_and_version",
        AsyncMock(
            return_value=SimpleNamespace(
                tbox=snippet, abox=prefix + ":instance a :Child ."
            )
        ),
    )
    monkeypatch.setattr(
        ontology_merge, "get_target_ontology_context", lambda *args, **kwargs: target
    )

    def apply(**kwargs):
        result = evaluate_and_apply_merge(**kwargs)
        result.response["credentials"] = "PRIVATE-EXTRA"
        result.response["patch"]["private_state"] = "PRIVATE-EXTRA"
        return result

    monkeypatch.setattr(ontology_merge, "evaluate_and_apply_merge", apply)
    monkeypatch.setattr(
        ontology_merge, "FileMergeDebugWriter", lambda: FileMergeDebugWriter(tmp_path)
    )
    app = FastAPI()
    app.include_router(ontology_merge.create_ontology_merge_router())
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    with TestClient(app) as client:
        response = client.post(
            "/api/ontology/merge-prepare",
            json={
                "regest_id": "r1",
                "version": "1.0.0",
                "target_ontology_version": "1.0.0",
                "decisions": [
                    {
                        "operation": parent_operation,
                        "source_iri": "http://example.org/Parent",
                    },
                    {"operation": "add", "source_iri": "http://example.org/Child"},
                ],
            },
        )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == expected_status
    assert data["can_apply"] is (expected_status == "applied")
    assert data["patch"]["applied_decision_count"] == 2
    assert "PRIVATE-EXTRA" not in response.text
    if expected_status == "applied":
        assert "Child" in data["edited_snippet_tbox"]
        assert "instance" in data["edited_snippet_abox"]
        assert data["merged_ontology_files"]
    else:
        assert data["conflicts"][0]["unresolved_iri"] == "http://example.org/Parent"
        assert "edited_snippet_tbox" not in data
        assert list(tmp_path.iterdir()) == []
