"""Offline contracts for shared immutable Mongo snapshot storage."""

from __future__ import annotations
from copy import deepcopy
import pytest
from datamodel_workflow.datamodel_snapshots.models import ModuleSource
from datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from datamodel_workflow.datamodel_snapshots.content_cache import (
    SnapshotIntegrityError,
)

from tests.support.snapshots import cache, pinned


def test_immutable_source_is_idempotent_and_tampering_is_rejected():
    store = cache()
    store.put_source(pinned())
    store.put_source(pinned())
    assert store.get_source("HisQu/Repo", "a" * 40, "core/a.ttl").content == b"hello"
    before = deepcopy(store.blobs.data)
    with pytest.raises(SnapshotIntegrityError):
        store.put_source(pinned(b"altered"))
    assert store.blobs.data == before
    next(iter(store.blobs.data.values()))["content"] = b"tampered"
    with pytest.raises(SnapshotIntegrityError):
        store.get_source("HisQu/Repo", "a" * 40, "core/a.ttl")
    assert next(iter(store.blobs.data.values()))["content"] == b"tampered"


def test_manifest_is_published_after_sources_and_verified_on_read():
    store = cache()
    source = pinned(
        b"@prefix owl: <http://www.w3.org/2002/07/owl#> . <https://e.org/a> a owl:Ontology ."
    )
    manifest = build_snapshot(
        root_module_ids=("a",),
        modules=(
            ModuleSource(module_id="a", ontology_iri="https://e.org/a", tbox=source),
        ),
    ).manifest
    with pytest.raises(SnapshotIntegrityError):
        store.put_manifest(manifest)
    assert store.manifests.data == {} and store.blobs.data == {}
    store.put_source(source)
    store.put_manifest(manifest)
    store.put_manifest(manifest)
    assert store.get_manifest(manifest.closure_sha256) == manifest
    next(iter(store.manifests.data.values()))["manifest"] = "{}"
    with pytest.raises(SnapshotIntegrityError):
        store.get_manifest(manifest.closure_sha256)
    assert next(iter(store.manifests.data.values()))["manifest"] == "{}"
    assert (
        store.get_source(source.repository, source.commit_sha, source.path).content
        == source.content
    )


@pytest.mark.parametrize("payload", [None, 123, "{", "{}"])
def test_malformed_persisted_manifest_has_one_integrity_error(payload: object) -> None:
    store = cache()
    record = {"_id": "a" * 64}
    if payload is not None:
        record["manifest"] = payload
    store.manifests.insert_one(record)
    with pytest.raises(SnapshotIntegrityError):
        store.get_manifest("a" * 64)
    assert store.manifests.data == {"a" * 64: record}


def test_repository_invalidation_advances_generation_and_preserves_tag_origin():
    store = cache()
    assert store.put_ref(
        "HisQu/Repo", "tag", "v1", commit_sha="a" * 40, etag='"etag"', generation=0
    )
    store.invalidate("HisQu/Repo")
    original = store.get_ref("HisQu/Repo", "tag", "v1")
    assert original["generation"] == 1 and original["invalidated"]
    assert not store.put_ref(
        "HisQu/Repo", "tag", "v1", commit_sha="b" * 40, etag=None, generation=0
    )
    assert store.put_ref(
        "HisQu/Repo", "tag", "v1", commit_sha="b" * 40, etag=None, generation=1
    )
    moved = store.get_ref("HisQu/Repo", "tag", "v1")
    assert moved["first_commit_sha"] == "a" * 40
    assert moved["commit_sha"] == "b" * 40


def test_first_tag_pin_is_atomic_across_two_racing_resolvers():
    store = cache()
    store.ensure_ref("HisQu/Repo", "tag", "v1")
    # Both callers observed a marker without a first pin. The first successful
    # update establishes immutable history; the second may update current head.
    assert store.put_ref(
        "HisQu/Repo", "tag", "v1", commit_sha="a" * 40, etag=None, generation=0
    )
    assert not store.put_ref(
        "HisQu/Repo", "tag", "v1", commit_sha="b" * 40, etag=None, generation=0
    )
    assert store.put_ref(
        "HisQu/Repo", "tag", "v1", commit_sha="b" * 40, etag=None, generation=1
    )
    assert store.get_ref("HisQu/Repo", "tag", "v1")["first_commit_sha"] == "a" * 40
