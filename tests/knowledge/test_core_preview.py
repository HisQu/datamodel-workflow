"""The viewer consumes one pinned snapshot and serves only its selected graph."""

from __future__ import annotations

from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from rdflib import Graph
from rdflib.compare import isomorphic

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import PinnedSource
from datamodel_workflow.datamodel_snapshots.ports import ResolvedRef
from datamodel_workflow.routes.core_preview import create_core_preview_router
from datamodel_workflow.threads.config import WorkflowConfig
from tests.support.snapshots import cache

REPO = "HisQu/Models"
OTHER = "Other/Imports"
A, B, C, E = (character * 40 for character in "abce")
IRIS = {key: f"https://example.org/{key}" for key in ("a", "b", "external")}
PATHS = {key: f"ontology/{key}.ttl" for key in IRIS}


def turtle(module_id: str, term: str) -> bytes:
    return (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{IRIS[module_id]}> a owl:Ontology .\n"
        f"<{IRIS[module_id]}#{term}> a owl:Class .\n"
    ).encode()


@dataclass
class Source:
    """Offline verified source with the real immutable snapshot cache."""

    files: dict[tuple[str, str, str], bytes]
    stale: bool = False

    def __post_init__(self) -> None:
        self.cache = cache()
        self.reads: list[tuple[str, str, str]] = []
        self.refs: list[tuple[str, str, str]] = []

    def resolve_ref(
        self,
        repository: str,
        ref_type: str,
        ref_name: str,
        *,
        allow_stale: bool = False,
    ) -> ResolvedRef:
        self.refs.append((repository, ref_type, ref_name))
        assert ref_type == "commit"
        return ResolvedRef(
            repository,
            "commit",
            ref_name,
            ref_name,
            "stale" if self.stale else "verified",
        )

    def read_pinned_file(
        self, repository: str, commit_sha: str, path: str
    ) -> PinnedSource:
        key = (repository, commit_sha, path)
        self.reads.append(key)
        pinned = PinnedSource(
            repository=repository,
            commit_sha=commit_sha,
            path=path,
            content=self.files[key],
        )
        self.cache.put_source(pinned)
        return pinned


def source() -> Source:
    return Source(
        {
            (REPO, A, PATHS["a"]): turtle("a", "A"),
            (REPO, B, PATHS["b"]): turtle("b", "B"),
            (REPO, C, PATHS["a"]): turtle("a", "Revised"),
            (OTHER, E, PATHS["external"]): turtle("external", "Imported"),
        }
    )


def catalog(a_commit: str = A) -> SnapshotCatalog:
    return SnapshotCatalog.model_validate(
        {
            "root_module_ids": ["a", "b", "external"],
            "modules": [
                {
                    "module_id": module_id,
                    "ontology_iri": IRIS[module_id],
                    "tbox": {
                        "repository": OTHER if module_id == "external" else REPO,
                        "ref_type": "commit",
                        "ref_name": commit,
                        "path": PATHS[module_id],
                    },
                }
                for module_id, commit in (("a", a_commit), ("b", B), ("external", E))
            ],
        }
    )


def settings(selected: SnapshotCatalog | None = None) -> ApplicationSettings:
    return ApplicationSettings(
        snapshot_catalog=selected,
        workflow=WorkflowConfig(
            knowledge={
                "modules": [
                    {
                        "module_id": module_id,
                        "ontology_iri": IRIS[module_id],
                        "repository": REPO,
                        "path": PATHS[module_id],
                        "owned_namespaces": [IRIS[module_id] + "#"],
                    }
                    for module_id in ("a", "b")
                ]
            }
        ),
    )


def client(
    config: ApplicationSettings, reader: Source, *, authenticated: bool = True
) -> TestClient:
    app = FastAPI()
    app.include_router(
        create_core_preview_router(
            project_id=config.project.project_id,
            catalog=config.snapshot_catalog,
            knowledge=config.workflow.knowledge,
            source_factory=lambda: reader,  # type: ignore[arg-type]
        )
    )
    if authenticated:
        app.dependency_overrides[get_current_user] = lambda: {
            "_id": "reader",
            "permission_level": 0,
        }
    return TestClient(app)


def test_unconfigured_and_auth_scope_precede_source_reads() -> None:
    reader = source()
    disabled = client(settings(), reader)
    assert disabled.get("/api/datamodel/core-preview").json() == {
        "success": True,
        "enabled": False,
    }
    configured = client(settings(catalog()), reader)
    assert (
        configured.get("/api/datamodel/core-preview?project_id=other").status_code
        == 403
    )
    assert (
        client(settings(catalog()), reader, authenticated=False)
        .get("/api/datamodel/core-preview")
        .status_code
        == 401
    )
    assert reader.reads == []


def test_removed_preview_configuration_is_rejected() -> None:
    with pytest.raises(ValidationError) as rejected:
        ApplicationSettings(project={"core_preview": {"commit_sha": A}})
    assert [(error["type"], error["loc"]) for error in rejected.value.errors()] == [
        ("extra_forbidden", ("project", "core_preview"))
    ]


def test_unconfigured_ownership_is_unclassified_and_read_only() -> None:
    reader = source()
    config = ApplicationSettings(snapshot_catalog=catalog())
    response = client(config, reader).get("/api/datamodel/core-preview")
    assert response.status_code == 200, response.text
    assert {module["source_role"] for module in response.json()["modules"]} == {
        "unclassified",
    }
    assert all(module["read_only"] for module in response.json()["modules"])


def test_known_owner_source_mismatch_is_rejected() -> None:
    config = settings(catalog())
    assert (
        client(config, source()).get("/api/datamodel/core-preview").status_code == 200
    )
    changed = config.model_dump(mode="json")
    changed["workflow"]["knowledge"]["modules"][0]["path"] = "ontology/other.ttl"
    response = client(ApplicationSettings.model_validate(changed), source()).get(
        "/api/datamodel/core-preview"
    )
    assert response.status_code == 500
    detail = response.json()["detail"]
    assert detail["code"] == "integrity_violation"
    assert detail["message"] == "The request could not be completed."
    assert detail["error_id"]
    assert "ontology/other.ttl" not in response.text
    assert REPO not in response.text
    assert PATHS["a"] not in response.text
    assert (
        client(config, source()).get("/api/datamodel/core-preview").status_code == 200
    )


def test_selected_module_uses_independent_commits_and_no_eager_graphs() -> None:
    reader = source()
    web = client(settings(catalog()), reader)
    combined = web.get("/api/datamodel/core-preview")
    assert combined.status_code == 200, combined.text
    payload = combined.json()
    assert payload["freshness"] == "verified"
    assert payload["selected"]["module_id"] == "combined"
    assert (
        payload["selected"]["model"]["source"]["version"] == payload["closure_sha256"]
    )
    assert "warnings" not in payload
    modules = {item["id"]: item for item in payload["modules"]}
    assert {key: item["commit_sha"] for key, item in modules.items()} == {
        "a": A,
        "b": B,
        "external": E,
    }
    assert {key: item["source_role"] for key, item in modules.items()} == {
        "a": "owned",
        "b": "owned",
        "external": "imported",
    }
    assert all(
        item["read_only"]
        and item["ontology_iri"] == IRIS[key]
        and "model" not in item
        and "raw_ttl" not in item
        for key, item in modules.items()
    )
    assert any(
        "does not approve" in warning
        for warning in payload["selected"]["model"]["source"]["warnings"]
    )
    combined_graph = Graph().parse(data=payload["selected"]["raw_ttl"], format="turtle")
    expected_graph = Graph()
    for content in reader.files.values():
        if b"Revised" not in content:
            expected_graph += Graph().parse(data=content, format="turtle")
    assert isomorphic(combined_graph, expected_graph)

    reads_before = list(reader.reads)
    selected = web.get(
        "/api/datamodel/core-preview",
        params={
            "module_id": "b",
            "closure_sha256": payload["closure_sha256"],
        },
    )
    assert selected.status_code == 200, selected.text
    detail = selected.json()
    assert detail["freshness"] == "historical"
    assert detail["closure_sha256"] == payload["closure_sha256"]
    assert detail["selected"]["raw_ttl"].encode() == reader.files[(REPO, B, PATHS["b"])]
    assert detail["selected"]["model"]["source"]["version"] == B
    assert reader.reads == reads_before
    assert (
        detail["selected"]["model"]["source"]["ttlSha256"] == modules["b"]["ttl_sha256"]
    )
    pinned_combined = web.get(
        "/api/datamodel/core-preview",
        params={
            "closure_sha256": payload["closure_sha256"],
        },
    )
    assert pinned_combined.status_code == 200, pinned_combined.text
    assert reader.reads == reads_before


def test_stale_ref_remains_explicit_in_shared_viewer_warning() -> None:
    reader = source()
    reader.stale = True
    payload = (
        client(settings(catalog()), reader).get("/api/datamodel/core-preview").json()
    )
    assert payload["freshness"] == "stale"
    assert any(
        "stale immutable read" in warning
        for warning in payload["selected"]["model"]["source"]["warnings"]
    )


def test_pinned_module_survives_new_own_version_and_cache_tamper_blocks() -> None:
    reader = source()
    web = client(settings(catalog()), reader)
    old = web.get("/api/datamodel/core-preview").json()
    newer = (
        client(settings(catalog(C)), reader).get("/api/datamodel/core-preview").json()
    )
    assert newer["closure_sha256"] != old["closure_sha256"]
    before = {item["id"]: item for item in old["modules"]}
    after = {item["id"]: item for item in newer["modules"]}
    assert after["a"]["commit_sha"] == C
    assert after["b"] == before["b"]
    assert after["external"] == before["external"]
    assert (
        web.get(
            "/api/datamodel/core-preview",
            params={
                "module_id": "b",
                "closure_sha256": old["closure_sha256"],
            },
        ).status_code
        == 200
    )
    reader.cache.blobs.data[f"{REPO}@{B}:{PATHS['b']}"]["content"] = b"changed"
    corrupted = web.get(
        "/api/datamodel/core-preview",
        params={
            "module_id": "b",
            "closure_sha256": old["closure_sha256"],
        },
    )
    assert corrupted.status_code == 500
    assert corrupted.json()["detail"]["code"] == "integrity_violation"


def test_malformed_cached_manifest_returns_integrity_error() -> None:
    reader = source()
    web = client(settings(catalog()), reader)
    closure = web.get("/api/datamodel/core-preview").json()["closure_sha256"]
    reader.cache.manifests.data[closure]["manifest"] = "{}"
    corrupted = web.get(
        "/api/datamodel/core-preview",
        params={
            "module_id": "a",
            "closure_sha256": closure,
        },
    )
    assert corrupted.status_code == 500
    assert corrupted.json()["detail"]["code"] == "integrity_violation"


def test_pinned_closure_scope_unknown_module_and_bad_hash_fail_closed() -> None:
    reader = source()
    original = client(settings(catalog()), reader)
    closure = original.get("/api/datamodel/core-preview").json()["closure_sha256"]
    assert (
        original.get(
            "/api/datamodel/core-preview",
            params={
                "module_id": "missing",
                "closure_sha256": closure,
            },
        ).status_code
        == 404
    )
    assert (
        original.get(
            "/api/datamodel/core-preview",
            params={
                "closure_sha256": "bad",
            },
        ).status_code
        == 422
    )
    other_catalog = catalog().model_dump(mode="json")
    other_catalog["modules"][0]["tbox"]["path"] = "different.ttl"
    other = client(settings(SnapshotCatalog.model_validate(other_catalog)), reader)
    assert (
        other.get(
            "/api/datamodel/core-preview",
            params={
                "module_id": "a",
                "closure_sha256": closure,
            },
        ).status_code
        == 404
    )
    assert reader.reads.count((REPO, B, PATHS["b"])) == 1
