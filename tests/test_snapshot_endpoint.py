"""Configured snapshot API stays scoped and preserves historical pins."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.datamodel_workflow.auth import get_current_user
from src.datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from src.datamodel_workflow.datamodel_snapshots.content_cache import MongoSnapshotCache
from src.datamodel_workflow.datamodel_snapshots.source import SnapshotSource
from src.datamodel_workflow.routes.datamodel_snapshots import create_snapshot_router
from tests.test_content_cache import Collection
from tests.test_snapshot_source import FakeGet, file, ref

REPO = "HisQu/Repo"
A, B = "a" * 40, "b" * 40
IRI = "https://example.org/a"
TTL = (b"@prefix owl: <http://www.w3.org/2002/07/owl#> . "
       b"<https://example.org/a> a owl:Ontology .")


def catalog() -> SnapshotCatalog:
    return SnapshotCatalog.model_validate({
        "root_module_ids": ["a"],
        "modules": [{
            "module_id": "a", "ontology_iri": IRI,
            "tbox": {"repository": REPO, "ref_type": "branch",
                     "ref_name": "main", "path": "core/a.ttl"},
        }],
    })


def client(selected: SnapshotCatalog | None, source: SnapshotSource,
           *, authenticated: bool = True) -> TestClient:
    app = FastAPI()
    app.include_router(create_snapshot_router(
        catalog=selected, project_id="rg", source_factory=lambda: source,
    ))
    if authenticated:
        app.dependency_overrides[get_current_user] = lambda: {
            "_id": "reader", "permission_level": 0,
        }
    return TestClient(app)


def test_catalog_validation_rejects_missing_root_and_bad_source_path():
    with pytest.raises(ValidationError, match="unknown snapshot root"):
        SnapshotCatalog.model_validate({
            "root_module_ids": ["missing"], "modules": catalog().model_dump()["modules"],
        })
    bad = catalog().model_dump()
    bad["modules"][0]["tbox"]["path"] = "../other.ttl"
    with pytest.raises(ValidationError, match="repository-relative"):
        SnapshotCatalog.model_validate(bad)


def test_unconfigured_or_wrong_project_never_uses_source():
    get = FakeGet()
    source = SnapshotSource(MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection(),
    ), get)
    web = client(None, source)
    assert web.get("/api/datamodel/snapshots/current").status_code == 409
    assert web.get("/api/datamodel/snapshots/current?project_id=other").status_code == 403
    assert get.calls == []


def test_current_and_historical_are_pinned_and_scope_checked():
    get = FakeGet()
    get.answers = [ref(A), file(TTL), ref(B), file(TTL)]
    source = SnapshotSource(MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection(),
    ), get)
    web = client(catalog(), source)
    first = web.get("/api/datamodel/snapshots/current")
    assert first.status_code == 200
    assert first.json()["freshness"] == "verified"
    assert first.json()["manifest"]["modules"][0]["tbox"]["commit_sha"] == A
    closure = first.json()["closure_sha256"]
    source.invalidate(REPO)
    second = web.get("/api/datamodel/snapshots/current")
    assert second.status_code == 200
    assert second.json()["closure_sha256"] != closure
    old = web.get(f"/api/datamodel/snapshots/{closure}")
    assert old.status_code == 200
    assert old.json()["freshness"] == "historical"
    assert old.json()["manifest"] == first.json()["manifest"]
    assert len(get.calls) == 4
    assert web.get(f"/api/datamodel/snapshots/{closure}?project_id=other").status_code == 403


def test_historical_hash_cannot_cross_a_different_configured_project():
    get = FakeGet()
    get.answers = [ref(A), file(TTL)]
    source = SnapshotSource(MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection(),
    ), get)
    closure = client(catalog(), source).get(
        "/api/datamodel/snapshots/current"
    ).json()["closure_sha256"]
    other = catalog().model_dump()
    other["modules"][0]["tbox"]["path"] = "other/a.ttl"
    cross = client(SnapshotCatalog.model_validate(other), source)
    assert cross.get(f"/api/datamodel/snapshots/{closure}").status_code == 404
