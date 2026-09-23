from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from rdflib import BNode, Graph, OWL, RDF, URIRef
from requests import RequestException

from src.datamodel_workflow.application_settings import (
    ApplicationSettings, load_application_settings,
)
from src.datamodel_workflow.auth import get_current_user
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.projects.config import CorePreviewConfig, ProjectConfig
from src.datamodel_workflow.projects.context import ActorRef, DatamodelSelector, RunContext
from src.datamodel_workflow.routes.core_preview import create_core_preview_router
from src.datamodel_workflow.services.core_preview import read_core_preview
from src.datamodel_workflow.services.ontology_files import (
    ProjectAccessError, configuration_sha256,
)


CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "core_preview.yaml"
EXPECTED_MODULES = {
    "fco", "fco_extraction", "rgo_core", "rgo_bibliography", "rgo_events", "rgo_geo",
}
PREFIXES = "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"


@pytest.fixture
def settings():
    return load_application_settings(environ={}, config_files=[CONFIG_PATH])


def _client(settings, fetch_file, *, authenticated=True):
    app = FastAPI()
    app.include_router(create_core_preview_router(settings=settings, fetch_file=fetch_file))
    if authenticated:
        app.dependency_overrides[get_current_user] = lambda: {
            "_id": "ordinary-reader", "permission_level": 0,
        }
    return TestClient(app)


def _context(settings):
    return RunContext(
        project_id=settings.project.project_id,
        actor=ActorRef(user_id="ordinary-reader", permission_level=0),
        operation="ontology:read",
        configuration_sha256=configuration_sha256(settings),
        datamodel=DatamodelSelector(
            ref_type="commit", ref_name=settings.project.core_preview.commit_sha,
        ),
    )


def _no_fetch(*args, **kwargs):
    pytest.fail("Rejected or disabled preview must not access repository sources")


def _simple_fetch(repository, path, *, ref_type, ref_name):
    return PREFIXES + f"<urn:{Path(path).stem}> a owl:Class .\n", "file-history", "blob"


def test_optional_preview_has_no_repository_access():
    client = _client(ApplicationSettings(), _no_fetch)
    response = client.get("/api/datamodel/core-preview")
    assert response.status_code == 200
    assert response.json() == {"success": True, "enabled": False}


@pytest.mark.parametrize("authenticated,project_id,status", [
    (False, None, 401), (True, "other", 403), (True, " ", 422),
])
def test_preview_auth_and_scope_precede_io(settings, authenticated, project_id, status):
    client = _client(settings, _no_fetch, authenticated=authenticated)
    params = {"project_id": project_id} if project_id is not None else {}
    assert client.get("/api/datamodel/core-preview", params=params).status_code == status


def test_non_rg_configuration_is_not_an_access_grant(settings):
    other = ApplicationSettings(project=ProjectConfig(
        project_id="other", core_preview=settings.project.core_preview,
    ))
    assert _client(other, _no_fetch).get("/api/datamodel/core-preview").status_code == 403


def test_core_configuration_is_explicit_complete_and_immutable(settings):
    config = settings.project.core_preview
    assert config is not None
    assert {module.id for module in config.modules} == EXPECTED_MODULES
    assert len(config.modules) == 6
    assert all(module.path == f"src/ontology/{module.id}.ttl" for module in config.modules)
    with pytest.raises(ValidationError, match="frozen"):
        config.commit_sha = "a" * 40
    with pytest.raises(ValidationError, match="frozen"):
        config.modules[0].path = "changed.ttl"


@pytest.mark.parametrize("field,value", [
    ("repository", "../Other"), ("repository", ".."),
    ("commit_sha", "core"), ("commit_sha", "a" * 39),
    ("modules", []),
    ("modules", [{"id": "one", "path": "../escape.ttl"}]),
    ("modules", [{"id": "one", "path": "https://example.com/file.ttl"}]),
    ("modules", [{"id": "one", "path": "a.ttl"}, {"id": "one", "path": "b.ttl"}]),
    ("modules", [{"id": "one", "path": "a.ttl"}, {"id": "two", "path": "a.ttl"}]),
])
def test_invalid_source_configuration_is_rejected(settings, field, value):
    data = settings.project.core_preview.model_dump()
    data[field] = value
    with pytest.raises(ValidationError):
        CorePreviewConfig.model_validate(data)


def test_pinned_six_module_preview_has_exact_hashes_and_shared_models(settings):
    calls = []

    def fetch(repository, path, *, ref_type, ref_name):
        # Sync repository work must not occupy the HTTP event loop.
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        calls.append((repository, path, ref_type, ref_name))
        return _simple_fetch(repository, path, ref_type=ref_type, ref_name=ref_name)

    response = _client(settings, fetch).get("/api/datamodel/core-preview")
    assert response.status_code == 200
    payload = response.json()
    config = settings.project.core_preview
    assert calls == [
        (config.repository, module.path, "commit", config.commit_sha)
        for module in config.modules
    ]
    assert payload["enabled"] is True
    assert payload["repository"] == f"HisQu/{config.repository}"
    assert payload["commit_sha"] == config.commit_sha
    assert {module["id"] for module in payload["modules"]} == EXPECTED_MODULES
    for module in payload["modules"]:
        exact_hash = utf8_sha256(module["raw_ttl"])
        assert module["ttl_sha256"] == exact_hash
        assert module["model"]["source"]["ttlSha256"] == exact_hash
        assert module["model"]["source"]["version"] == config.commit_sha
        assert module["model"]["source"]["classification"] == "explicit_normalized"
    metadata = {
        "repository": payload["repository"],
        "commit_sha": config.commit_sha,
        "modules": sorted(
            [{key: module[key] for key in ("id", "path", "ttl_sha256")}
             for module in payload["modules"]],
            key=lambda module: module["id"],
        ),
    }
    assert payload["manifest_sha256"] == utf8_sha256(json.dumps(
        metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ))
    assert payload["model"]["source"]["ttlSha256"] == utf8_sha256(payload["raw_ttl"])
    assert "closure_sha256" not in payload
    assert any("External imports are not resolved" in value for value in payload["warnings"])
    assert any("no SHACL" in value for value in payload["warnings"])
    assert _client(settings, _no_fetch).post("/api/datamodel/core-preview").status_code == 405


def test_module_parsing_keeps_prefixes_and_blank_nodes_separate(settings):
    paths = [module.path for module in settings.project.core_preview.modules]

    def fetch(repository, path, **kwargs):
        index = paths.index(path)
        content = (
            PREFIXES + f"@prefix : <urn:module-{index}:> .\n"
            ":Class a owl:Class; <urn:restriction> _:same .\n"
            "_:same <urn:value> :Class .\n"
            ":ontology a owl:Ontology; owl:imports <https://unresolved.invalid/ontology> .\n"
        )
        return content, None, "blob"

    payload = read_core_preview(settings=settings, context=_context(settings), fetch_file=fetch)
    graph = Graph().parse(data=payload["raw_ttl"], format="turtle")
    nodes = []
    for index in range(6):
        subject = URIRef(f"urn:module-{index}:Class")
        assert (subject, RDF.type, OWL.Class) in graph
        restriction = graph.value(subject, URIRef("urn:restriction"))
        assert isinstance(restriction, BNode)
        assert (restriction, URIRef("urn:value"), subject) in graph
        nodes.append(restriction)
    assert len(set(nodes)) == 6
    assert len(set(graph.objects(None, OWL.imports))) == 1
    # Content-hash identity remains stable despite blank-node serialization IDs.
    second = read_core_preview(settings=settings, context=_context(settings), fetch_file=fetch)
    assert second["manifest_sha256"] == payload["manifest_sha256"]


def test_core_definitions_are_readable_and_duplicate_annotations_are_collapsed(settings):
    def fetch(repository, path, **kwargs):
        content = PREFIXES + '''
            @prefix obo: <http://purl.obolibrary.org/obo/> .
            @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
            <urn:Factoid> a owl:Class ;
                obo:IAO_0000115 "A claim supported by a source."@en,
                    "Eine quellenbasierte Aussage."@de ;
                skos:definition "A claim supported by a source."@en .
        '''
        return content, None, "blob"

    payload = read_core_preview(settings=settings, context=_context(settings), fetch_file=fetch)
    for model in [payload["model"], *[module["model"] for module in payload["modules"]]]:
        factoid = next(entity for entity in model["entitiesByType"]["classes"] if entity["iri"] == "urn:Factoid")
        assert len(factoid["definition"]) == 2
        assert {value["language"] for value in factoid["definition"]} == {"de", "en"}
        assert {value["value"] for value in factoid["definition"]} == {
            "A claim supported by a source.", "Eine quellenbasierte Aussage.",
        }


@pytest.mark.parametrize("failure", ["missing", "invalid", "empty"])
def test_one_failed_module_rejects_entire_preview_without_leaking_details(settings, failure):
    failed = settings.project.core_preview.modules[2]

    def fetch(repository, path, **kwargs):
        if path != failed.path:
            return _simple_fetch(repository, path, **kwargs)
        if failure == "missing":
            raise RequestException("private upstream diagnostics")
        return "not turtle" if failure == "invalid" else "", None, "blob"

    response = _client(settings, fetch).get("/api/datamodel/core-preview")
    assert response.status_code == 502
    assert failed.id in response.json()["detail"]
    assert failed.path in response.json()["detail"]
    assert "private upstream diagnostics" not in response.text
    assert "modules" not in response.json()


@pytest.mark.parametrize("change", [
    {"project_id": "other"}, {"operation": "ontology:publish"},
    {"configuration_sha256": "0" * 64},
    {"datamodel": DatamodelSelector(ref_type="branch", ref_name="core")},
    {"datamodel": DatamodelSelector(ref_type="commit", ref_name="a" * 40)},
])
def test_service_rejects_wrong_scope_or_stale_context_before_io(settings, change):
    context = _context(settings).model_copy(update=change)
    with pytest.raises(ProjectAccessError):
        read_core_preview(settings=settings, context=context, fetch_file=_no_fetch)


def test_injected_configurations_do_not_leak_across_apps(settings, monkeypatch):
    monkeypatch.setenv("DMW_PROJECT__CORE_PREVIEW__REPOSITORY", "MustNotLeak")
    calls = []

    def fetch(repository, path, **kwargs):
        calls.append((repository, kwargs["ref_name"]))
        return _simple_fetch(repository, path, **kwargs)

    clients = []
    for repository, commit in (("First", "a" * 40), ("Second", "b" * 40)):
        config = settings.project.core_preview.model_copy(update={
            "repository": repository, "commit_sha": commit,
        })
        clients.append(_client(ApplicationSettings(project=ProjectConfig(core_preview=config)), fetch))
    first = clients[0].get("/api/datamodel/core-preview").json()
    second = clients[1].get("/api/datamodel/core-preview").json()
    repeated = clients[0].get("/api/datamodel/core-preview").json()
    assert calls == [("First", "a" * 40)] * 6 + [("Second", "b" * 40)] * 6 + [("First", "a" * 40)] * 6
    assert first["manifest_sha256"] != second["manifest_sha256"]
    assert first["manifest_sha256"] == repeated["manifest_sha256"]
