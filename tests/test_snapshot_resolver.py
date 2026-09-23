"""Snapshot closure loading remains pinned after mutable ref movement."""

from __future__ import annotations

import base64
from collections.abc import Mapping

import pytest

from src.datamodel_workflow.datamodel_snapshots.content_cache import (
    MongoSnapshotCache,
    SnapshotIntegrityError,
)
from src.datamodel_workflow.datamodel_snapshots.models import git_blob_sha
from src.datamodel_workflow.datamodel_snapshots.resolver import (
    ArtifactRequest,
    ModuleRequest,
    SnapshotResolver,
    SourceRequest,
)
from src.datamodel_workflow.datamodel_snapshots.source import SnapshotSource
from tests.test_content_cache import Collection

A, B = "a" * 40, "b" * 40
REPO = "HisQu/Repo"
IRI = "https://example.org/a"
TTL = f"@prefix owl: <http://www.w3.org/2002/07/owl#> . <{IRI}> a owl:Ontology .".encode()


class Response:
    def __init__(self, payload: dict) -> None:
        self.status_code = 200
        self.headers = {}
        self.payload = payload

    def json(self) -> dict:
        return self.payload

    def raise_for_status(self) -> None:
        pass


def test_pinned_closure_and_artifact_survive_branch_movement_offline():
    store = MongoSnapshotCache(refs=Collection(), blobs=Collection(), manifests=Collection())
    heads = [A, B]
    def request(url: str, headers: Mapping[str, str]) -> Response:
        if "/git/ref/" in url:
            return Response({"object": {"sha": heads.pop(0), "type": "commit"}})
        content = TTL if "a.ttl" in url else b"shape-v1"
        return Response({"type": "file", "encoding": "base64",
                         "content": base64.b64encode(content).decode(),
                         "sha": git_blob_sha(content)})
    resolver = SnapshotResolver(SnapshotSource(store, request))
    ref = SourceRequest(REPO, "branch", "main", "a.ttl")
    shape = SourceRequest(REPO, "branch", "main", "a.shape.ttl")
    module = ModuleRequest("a", IRI, ref, (ArtifactRequest("shapes", shape),))
    first = resolver.resolve(root_module_ids=("a",), modules=(module,))
    assert first.freshness == "verified"
    store.invalidate(REPO)
    second = resolver.resolve(root_module_ids=("a",), modules=(module,))
    assert first.closure_sha256 != second.closure_sha256
    restored = resolver.load(first.closure_sha256)
    assert restored is not None and restored.manifest == first.build.manifest
    assert restored.closure_sha256 == first.closure_sha256
    store.blobs.data.pop(f"{REPO}@{A}:a.ttl")
    with pytest.raises(SnapshotIntegrityError, match="missing"):
        resolver.load(first.closure_sha256)
