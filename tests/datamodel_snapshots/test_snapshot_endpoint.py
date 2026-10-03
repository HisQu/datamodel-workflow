"""Configured snapshot API stays scoped and preserves historical pins."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from datamodel_workflow.runtime.snapshot_content_cache import MongoSnapshotCache
from datamodel_workflow.runtime.snapshot_source import SnapshotSource
from datamodel_workflow.routes.datamodel_snapshots import create_snapshot_router
from tests.support.snapshots import Collection, catalog
from tests.support.snapshot_http import FakeGet, file, ref

REPO = "HisQu/Repo"
A, B = "a" * 40, "b" * 40
TTL = (
    b"@prefix owl: <http://www.w3.org/2002/07/owl#> . "
    b"<https://example.org/a> a owl:Ontology ."
)


def client(
    selected: SnapshotCatalog | None,
    source: SnapshotSource,
    *,
    authenticated: bool = True,
) -> TestClient:
    app = FastAPI()
    app.include_router(
        create_snapshot_router(
            catalog=selected,
            project_id="rg",
            source_factory=lambda: source,
        )
    )
    if authenticated:
        app.dependency_overrides[get_current_user] = lambda: {
            "_id": "reader",
            "permission_level": 0,
        }
    return TestClient(app)


def test_catalog_validation_rejects_missing_root_and_bad_source_path():
    with pytest.raises(ValidationError) as root:
        SnapshotCatalog.model_validate(
            {
                "root_module_ids": ["missing"],
                "modules": catalog().model_dump()["modules"],
            }
        )
    assert [(error["type"], error["loc"]) for error in root.value.errors()] == [
        ("value_error", ())
    ]
    bad = catalog().model_dump()
    bad["modules"][0]["tbox"]["path"] = "../other.ttl"
    with pytest.raises(ValidationError) as path:
        SnapshotCatalog.model_validate(bad)
    assert [(error["type"], error["loc"]) for error in path.value.errors()] == [
        ("value_error", ("path",)),
    ]
    assert bad["modules"][0]["tbox"]["path"] == "../other.ttl"


def test_unconfigured_or_wrong_project_never_uses_source():
    get = FakeGet()
    source = SnapshotSource(
        MongoSnapshotCache(
            refs=Collection(),
            blobs=Collection(),
            manifests=Collection(),
        ),
        get,
    )
    web = client(None, source)
    assert web.get("/api/datamodel/snapshots/current").status_code == 409
    assert (
        web.get("/api/datamodel/snapshots/current?project_id=other").status_code == 403
    )
    assert get.calls == []


def test_current_and_historical_are_pinned_and_scope_checked():
    get = FakeGet()
    get.answers = [ref(A), file(TTL), ref(B), file(TTL)]
    source = SnapshotSource(
        MongoSnapshotCache(
            refs=Collection(),
            blobs=Collection(),
            manifests=Collection(),
        ),
        get,
    )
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
    assert (
        web.get(f"/api/datamodel/snapshots/{closure}?project_id=other").status_code
        == 403
    )


def test_historical_hash_cannot_cross_a_different_configured_project():
    get = FakeGet()
    get.answers = [ref(A), file(TTL)]
    source = SnapshotSource(
        MongoSnapshotCache(
            refs=Collection(),
            blobs=Collection(),
            manifests=Collection(),
        ),
        get,
    )
    closure = (
        client(catalog(), source)
        .get("/api/datamodel/snapshots/current")
        .json()["closure_sha256"]
    )
    other = catalog().model_dump()
    other["modules"][0]["tbox"]["path"] = "other/a.ttl"
    cross = client(SnapshotCatalog.model_validate(other), source)
    assert cross.get(f"/api/datamodel/snapshots/{closure}").status_code == 404


@pytest.mark.parametrize(
    "content,code",
    [
        (b"\xff", "snapshot.module.utf8_invalid"),
        (b"<broken", "snapshot.module.turtle_invalid"),
        (
            b"<https://example.org/other> a <http://www.w3.org/2002/07/owl#Ontology> .",
            "snapshot.module.declarations_mismatch",
        ),
    ],
)
def test_current_snapshot_rejections_keep_status_code_and_safe_detail(content, code):
    get = FakeGet()
    get.answers = [ref(A), file(content), ref(B), file(TTL)]
    source = SnapshotSource(
        MongoSnapshotCache(
            refs=Collection(),
            blobs=Collection(),
            manifests=Collection(),
        ),
        get,
    )
    web = client(catalog(), source)
    response = web.get("/api/datamodel/snapshots/current")
    assert response.status_code == 409
    assert response.json()["detail"] == {
        "code": code,
        "message": "The configured ontology modules cannot form a valid snapshot.",
    }
    assert "core/a.ttl" not in response.text
    assert web.get("/api/datamodel/snapshots/current").status_code == 200


def test_upstream_protocol_error_is_coded_and_keeps_source_status():
    get = FakeGet()
    get.answers = [ref("invalid"), ref(A), file(TTL)]
    source = SnapshotSource(
        MongoSnapshotCache(
            refs=Collection(),
            blobs=Collection(),
            manifests=Collection(),
        ),
        get,
    )
    web = client(catalog(), source)
    response = web.get("/api/datamodel/snapshots/current")
    assert response.status_code == 502
    assert response.json()["detail"] == {
        "code": "snapshot.source.sha_invalid",
        "message": "The ontology source could not be read.",
    }
    assert REPO not in response.text
    assert web.get("/api/datamodel/snapshots/current").status_code == 200
