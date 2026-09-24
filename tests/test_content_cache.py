"""Offline contracts for shared immutable Mongo snapshot storage."""

from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

import pytest
from pymongo.errors import DuplicateKeyError

from src.datamodel_workflow.datamodel_snapshots import ModuleSource, PinnedSource, build_snapshot
from src.datamodel_workflow.datamodel_snapshots.content_cache import (
    MongoSnapshotCache,
    SnapshotIntegrityError,
)


class Collection:
    def __init__(self) -> None:
        self.data: dict[str, dict] = {}

    def find_one(self, selector: dict) -> dict | None:
        return next((deepcopy(value) for value in self.data.values()
                     if all((k not in value) if v == {"$exists": False} else value.get(k) == v
                            for k, v in selector.items())), None)

    def insert_one(self, document: dict) -> None:
        if document["_id"] in self.data:
            raise DuplicateKeyError("duplicate")
        self.data[document["_id"]] = deepcopy(document)

    def update_one(self, selector: dict, update: dict) -> SimpleNamespace:
        found = self.find_one(selector)
        if found is None:
            return SimpleNamespace(matched_count=0)
        self.data[found["_id"]].update(update["$set"])
        for key, amount in update.get("$inc", {}).items():
            self.data[found["_id"]][key] += amount
        return SimpleNamespace(matched_count=1)

    def update_many(self, selector: dict, update: dict) -> None:
        for value in self.data.values():
            if all(value.get(k) == v for k, v in selector.items()):
                for key, amount in update.get("$inc", {}).items():
                    value[key] += amount
                value.update(update.get("$set", {}))


def cache() -> MongoSnapshotCache:
    return MongoSnapshotCache(refs=Collection(), blobs=Collection(), manifests=Collection())


def cached_resolver(sources):
    """Production offline reader with the shared in-memory Mongo contract fake."""
    from src.datamodel_workflow.datamodel_snapshots.resolver import SnapshotResolver
    from src.datamodel_workflow.datamodel_snapshots.source import SnapshotSource

    store = cache()
    for source in sources:
        store.put_source(source)

    def no_network(*args, **kwargs):
        raise AssertionError("frozen source reads must not fetch")

    return SnapshotResolver(SnapshotSource(store, no_network))


def pinned(content: bytes = b"hello") -> PinnedSource:
    return PinnedSource(repository="HisQu/Repo", commit_sha="a" * 40,
                        path="core/a.ttl", content=content)


def test_immutable_source_is_idempotent_and_tampering_is_rejected():
    store = cache()
    store.put_source(pinned())
    store.put_source(pinned())
    assert store.get_source("HisQu/Repo", "a" * 40, "core/a.ttl").content == b"hello"
    with pytest.raises(SnapshotIntegrityError, match="Conflicting"):
        store.put_source(pinned(b"altered"))
    next(iter(store.blobs.data.values()))["content"] = b"tampered"
    with pytest.raises(SnapshotIntegrityError, match="hash"):
        store.get_source("HisQu/Repo", "a" * 40, "core/a.ttl")


def test_manifest_is_published_after_sources_and_verified_on_read():
    store = cache()
    source = pinned(b"@prefix owl: <http://www.w3.org/2002/07/owl#> . <https://e.org/a> a owl:Ontology .")
    manifest = build_snapshot(root_module_ids=("a",), modules=(
        ModuleSource(module_id="a", ontology_iri="https://e.org/a", tbox=source),
    )).manifest
    with pytest.raises(SnapshotIntegrityError, match="Missing"):
        store.put_manifest(manifest)
    store.put_source(source)
    store.put_manifest(manifest)
    store.put_manifest(manifest)
    assert store.get_manifest(manifest.closure_sha256) == manifest
    next(iter(store.manifests.data.values()))["manifest"] = "{}"
    with pytest.raises(Exception):
        store.get_manifest(manifest.closure_sha256)


def test_repository_invalidation_advances_generation_and_preserves_tag_origin():
    store = cache()
    assert store.put_ref("HisQu/Repo", "tag", "v1", commit_sha="a" * 40,
                         etag='"etag"', generation=0)
    store.invalidate("HisQu/Repo")
    original = store.get_ref("HisQu/Repo", "tag", "v1")
    assert original["generation"] == 1 and original["invalidated"]
    assert not store.put_ref("HisQu/Repo", "tag", "v1", commit_sha="b" * 40,
                             etag=None, generation=0)
    assert store.put_ref("HisQu/Repo", "tag", "v1", commit_sha="b" * 40,
                         etag=None, generation=1)
    moved = store.get_ref("HisQu/Repo", "tag", "v1")
    assert moved["first_commit_sha"] == "a" * 40
    assert moved["commit_sha"] == "b" * 40


def test_first_tag_pin_is_atomic_across_two_racing_resolvers():
    store = cache()
    store.ensure_ref("HisQu/Repo", "tag", "v1")
    # Both callers observed a marker without a first pin. The first successful
    # update establishes immutable history; the second may update current head.
    assert store.put_ref("HisQu/Repo", "tag", "v1", commit_sha="a" * 40,
                         etag=None, generation=0)
    assert not store.put_ref("HisQu/Repo", "tag", "v1", commit_sha="b" * 40,
                             etag=None, generation=0)
    assert store.put_ref("HisQu/Repo", "tag", "v1", commit_sha="b" * 40,
                         etag=None, generation=1)
    assert store.get_ref("HisQu/Repo", "tag", "v1")["first_commit_sha"] == "a" * 40
