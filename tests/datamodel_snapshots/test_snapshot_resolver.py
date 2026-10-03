"""Snapshot closure loading remains pinned after mutable ref movement."""

from __future__ import annotations
from tests.support.snapshots import no_linked_data

from datamodel_workflow.runtime.bounded_execution import run_bounded

import base64
import hashlib
from collections.abc import Mapping

import pytest

from datamodel_workflow.runtime.snapshot_content_cache import MongoSnapshotCache
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel.snapshots.models import (
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
from datamodel_workflow.datamodel.snapshots.models import (
    ArtifactRequest,
    ModuleRequest,
    SourceRequest,
)
from datamodel_workflow.runtime.snapshot_source import SnapshotSource
from tests.support.snapshots import Collection

A, B = "a" * 40, "b" * 40
REPO = "HisQu/Repo"
IRI = "https://example.org/a"
TTL = (
    f"@prefix owl: <http://www.w3.org/2002/07/owl#> . <{IRI}> a owl:Ontology .".encode()
)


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
    store = MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection()
    )
    heads = [A, B]

    def request(url: str, headers: Mapping[str, str]) -> Response:
        if "/git/ref/" in url:
            return Response({"object": {"sha": heads.pop(0), "type": "commit"}})
        content = TTL if "a.ttl" in url else b"shape-v1"
        return Response(
            {
                "type": "file",
                "encoding": "base64",
                "content": base64.b64encode(content).decode(),
                "sha": git_blob_sha(content),
            }
        )

    resolver = SnapshotResolver(
        SnapshotSource(store, request),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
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
    missing = store.blobs.data.pop(f"{REPO}@{A}:a.ttl")
    with pytest.raises(SnapshotIntegrityError):
        resolver.load(first.closure_sha256)
    assert f"{REPO}@{A}:a.ttl" not in store.blobs.data
    assert resolver.load(second.closure_sha256).manifest == second.build.manifest
    store.blobs.data[f"{REPO}@{A}:a.ttl"] = missing
    assert resolver.load(first.closure_sha256).manifest == first.build.manifest


@pytest.mark.parametrize(
    "invalid",
    [
        b"<broken",
        b"<https://example.org/other> a <http://www.w3.org/2002/07/owl#Ontology> .",
    ],
)
def test_frozen_replay_reclassifies_invalid_rdf_as_integrity(invalid):
    store = MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection()
    )
    own = PinnedSource(repository=REPO, commit_sha=A, path="a.ttl", content=TTL)
    baseline = build_snapshot(
        root_module_ids=("a",),
        modules=(ModuleSource(module_id="a", ontology_iri=IRI, tbox=own),),
    )
    store.put_source(own)
    store.put_manifest(baseline.manifest)

    def offline(*args, **kwargs):
        pytest.fail("frozen replay must not read the network")

    resolver = SnapshotResolver(
        SnapshotSource(store, offline),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    assert resolver.load(baseline.closure_sha256).manifest == baseline.manifest
    damaged = own.model_copy(update={"commit_sha": B, "content": invalid})
    store.put_source(damaged)
    metadata = baseline.manifest.modules[0]
    damaged_source = metadata.tbox.model_copy(
        update={
            "commit_sha": B,
            "sha256": hashlib.sha256(invalid).hexdigest(),
            "blob_sha": git_blob_sha(invalid),
        }
    )
    manifest = baseline.manifest.model_copy(
        update={
            "modules": (metadata.model_copy(update={"tbox": damaged_source}),),
        }
    )
    store.put_manifest(manifest)
    with pytest.raises(IntegrityViolation) as failure:
        resolver.load(manifest.closure_sha256)
    assert failure.value.code == "integrity_violation"
    assert resolver.load(baseline.closure_sha256).manifest == baseline.manifest


def test_explicit_declaration_policy_survives_offline_replay_and_remains_scoped():
    secondary = "https://example.org/second-header"
    content = TTL + f" <{secondary}> a owl:Ontology .".encode()
    store = MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection()
    )

    def request(url: str, headers: Mapping[str, str]) -> Response:
        if "/git/ref/" in url:
            return Response({"object": {"sha": A, "type": "commit"}})
        return Response(
            {
                "type": "file",
                "encoding": "base64",
                "content": base64.b64encode(content).decode(),
                "sha": git_blob_sha(content),
            }
        )

    resolver = SnapshotResolver(
        SnapshotSource(store, request),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    ref = SourceRequest(REPO, "branch", "main", "a.ttl")
    module = ModuleRequest("a", IRI, ref, ontology_declarations=(secondary, IRI))
    catalog = SnapshotCatalog(root_module_ids=("a",), modules=(module,))
    result = resolver.resolve(
        root_module_ids=catalog.root_module_ids, modules=catalog.modules
    )
    assert catalog.allows_manifest(result.build.manifest)
    legacy_catalog = SnapshotCatalog(
        root_module_ids=("a",), modules=(ModuleRequest("a", IRI, ref),)
    )
    assert not legacy_catalog.allows_manifest(result.build.manifest)

    def offline(url: str, headers: Mapping[str, str]) -> Response:
        pytest.fail("historical snapshot must not read the network")

    historical = SnapshotResolver(
        SnapshotSource(store, offline),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    ).load(result.closure_sha256)
    assert historical is not None
    assert historical.manifest == result.build.manifest


def test_resolver_uses_independent_structural_ports_without_source_cache():
    from datamodel_workflow.datamodel.snapshots.ports import (
        HttpRdfResponse,
        LinkedDataPolicy,
        ResolvedRef,
    )
    from tests.support.snapshots import cache

    external = "https://external.test/model"
    content = (
        TTL
        + f" <{IRI}> <http://www.w3.org/2002/07/owl#imports> <{external}> .".encode()
    )
    pinned = PinnedSource(repository=REPO, commit_sha=A, path="a.ttl", content=content)
    store = cache()
    store.put_source(pinned)

    class Source:
        def resolve_ref(self, repository, ref_type, ref_name, *, allow_stale=False):
            return ResolvedRef(repository, ref_type, ref_name, A, "verified")

        def read_pinned_file(self, repository, commit_sha, path):
            return pinned

    calls = []

    def reader(url, policy):
        calls.append(url)
        return HttpRdfResponse(
            url,
            url,
            "text/turtle",
            "turtle",
            f"<{external}> a <http://www.w3.org/2002/07/owl#Ontology> .".encode(),
        )

    resolver = SnapshotResolver(
        Source(),
        content_store=store,
        linked_data_reader=reader,
        bounded_executor=run_bounded,
    )
    result = resolver.resolve(
        root_module_ids=("a",),
        modules=(ModuleRequest("a", IRI, SourceRequest(REPO, "commit", A, "a.ttl")),),
        linked_data_policy=LinkedDataPolicy(enabled=True),
    )
    assert calls == [external]
    assert result.build.manifest.linked_data is not None
    assert resolver.load(result.closure_sha256).manifest == result.build.manifest


@pytest.mark.parametrize("warm", [False, True], ids=["cold", "warm"])
def test_same_version_different_bytes_keep_distinct_content_closures(warm):
    """One exact release selector cannot alias different cached closure bytes."""
    from tests.support.snapshots import cache
    from tests.support.snapshot_http import FakeGet, ref, file, Response

    store = cache()
    transport = FakeGet()
    bodies = [
        TTL + b" <https://example.org/First> a <http://www.w3.org/2002/07/owl#Class> .",
        TTL
        + b" <https://example.org/Second> a <http://www.w3.org/2002/07/owl#Class> .",
    ]
    module = ModuleRequest("a", IRI, SourceRequest(REPO, "tag", "main_v1.0.0", "a.ttl"))
    if warm:
        # Populate the actual persistent byte store before recreating the reader.
        for commit, body in zip((A, B), bodies, strict=True):
            store.put_source(
                PinnedSource(
                    repository=REPO, commit_sha=commit, path="a.ttl", content=body
                )
            )
    resolver = SnapshotResolver(
        SnapshotSource(store, transport),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    snapshots = []
    for commit, body in zip((A, B), bodies, strict=True):
        transport.answers.append(ref(commit, etag=f'"{commit}"'))
        if not warm:
            transport.answers.append(file(body))
        snapshot = resolver.resolve(root_module_ids=("a",), modules=(module,))
        snapshots.append(snapshot)
        # Recreate the reader to prove warm hits survive process-local state loss.
        resolver = SnapshotResolver(
            SnapshotSource(store, transport),
            content_store=store,
            linked_data_reader=no_linked_data,
            bounded_executor=run_bounded,
        )
        transport.answers.append(Response(304))
        replay = resolver.resolve(root_module_ids=("a",), modules=(module,))
        assert replay.closure_sha256 == snapshot.closure_sha256
    assert snapshots[0].closure_sha256 != snapshots[1].closure_sha256
    assert snapshots[1].refs[0].ref_moved is True
    assert len(transport.calls) == (4 if warm else 6)
    ref_calls = [
        (url, headers) for url, headers in transport.calls if "/git/ref/" in url
    ]
    assert len({url for url, _ in ref_calls}) == 1
    assert ref_calls[2][1]["If-None-Match"] == f'"{A}"'
    for snapshot, body, commit in zip(snapshots, bodies, (A, B), strict=True):
        restored = resolver.load(snapshot.closure_sha256)
        assert restored.manifest == snapshot.build.manifest
        assert store.get_source(REPO, commit, "a.ttl").content == body
    assert transport.answers == []
