"""Opt-in WP4 storage contract against a disposable local Mongo database."""

from __future__ import annotations
from tests.support.snapshots import no_linked_data

from datamodel_workflow.runtime.bounded_execution import run_bounded

from collections.abc import Iterator, Mapping
from uuid import uuid4

import pytest
from pymongo import MongoClient

from datamodel_workflow.datamodel.snapshots.models import ModuleSource, PinnedSource
from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
from datamodel_workflow.runtime.snapshot_content_cache import MongoSnapshotCache
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
from datamodel_workflow.runtime.snapshot_source import SnapshotSource


@pytest.fixture
def disposable_caches() -> Iterator[tuple[MongoSnapshotCache, MongoSnapshotCache]]:
    uri = "mongodb://127.0.0.1:27027/?directConnection=true"
    name = f"dmw_wp4_disposable_{uuid4().hex}"
    assert name.startswith("dmw_wp4_disposable_")
    client = MongoClient(uri, serverSelectionTimeoutMS=2000)
    try:
        client.admin.command("ping")
        db = client[name]

        def make_cache() -> MongoSnapshotCache:
            return MongoSnapshotCache(
                refs=db["snapshot_refs"],
                blobs=db["snapshot_blobs"],
                manifests=db["snapshot_manifests"],
            )

        yield make_cache(), make_cache()
    finally:
        client.drop_database(name)
        client.close()


@pytest.mark.integration
def test_shared_mongo_atomic_invalidation_integrity_and_historical_load(
    disposable_caches: tuple[MongoSnapshotCache, MongoSnapshotCache],
) -> None:
    api, worker = disposable_caches
    repo, commit, path = "HisQu/Repo", "a" * 40, "core/a.ttl"
    assert api.ensure_ref(repo, "branch", "main")["generation"] == 0
    worker.invalidate(repo, ref_type="branch", ref_name="main")
    assert not api.put_ref(
        repo, "branch", "main", commit_sha=commit, etag='"old"', generation=0
    )
    assert worker.put_ref(
        repo, "branch", "main", commit_sha=commit, etag='"new"', generation=1
    )
    assert api.get_ref(repo, "branch", "main")["etag"] == '"new"'

    ttl = (
        b"@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        b"<https://example.org/a> a owl:Ontology ."
    )
    pinned = PinnedSource(repository=repo, commit_sha=commit, path=path, content=ttl)
    api.put_source(pinned)
    assert worker.get_source(repo, commit, path).content == ttl
    with pytest.raises(SnapshotIntegrityError):
        worker.put_source(pinned.model_copy(update={"content": b"changed"}))
    assert api.get_source(repo, commit, path).content == ttl

    manifest = build_snapshot(
        root_module_ids=("a",),
        modules=(
            ModuleSource(
                module_id="a", ontology_iri="https://example.org/a", tbox=pinned
            ),
        ),
    ).manifest
    api.put_manifest(manifest)

    def no_network(url: str, headers: Mapping[str, str]) -> None:
        raise AssertionError("Historical load must not access GitHub")

    restored = SnapshotResolver(
        SnapshotSource(worker, no_network),
        content_store=worker,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    ).load(manifest.closure_sha256)
    assert restored is not None and restored.manifest == manifest
