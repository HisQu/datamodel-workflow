"""Pinned CQ choices read only installed catalogue blobs from exact closures."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from datamodel_workflow.core.errors import ResourceNotFound

import datamodel_workflow.runtime.snapshots as runtime
from datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import (
    ArtifactRequest,
    ArtifactSource,
    ModuleRequest,
    ModuleSource,
    PinnedSource,
    SourceRequest,
    git_blob_sha,
)
from tests.support.snapshots import cached_resolver

COMMIT = "a" * 40


def _source(path: str, content: bytes) -> PinnedSource:
    return PinnedSource(
        repository="owner/model",
        commit_sha=COMMIT,
        path=path,
        content=content,
        expected_blob_sha=git_blob_sha(content),
    )


def _fixture(monkeypatch):
    pinned = []
    configured = []
    for module_id in ("left", "right"):
        iri = f"https://example.test/{module_id}#"
        tbox = _source(
            f"{module_id}.ttl",
            (
                f"<https://example.test/{module_id}#> "
                "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
                "<http://www.w3.org/2002/07/owl#Ontology> ."
            ).encode(),
        )
        cqs = _source(
            f"{module_id}-cqs.json",
            json.dumps(
                {
                    "schema_version": 1,
                    "module_id": module_id,
                    "cqs": [
                        {
                            "cq_id": f"{module_id}-q",
                            "question": f"Who is in {module_id}?",
                            "origin": "historian",
                            "revision": "review-1",
                            "module_id": module_id,
                            "scope": "document",
                            "query": "ASK { ?s ?p ?o }",
                        }
                    ],
                }
            ).encode(),
        )
        pinned.extend((tbox, cqs))
        configured.append(
            ModuleRequest(
                module_id=module_id,
                ontology_iri=iri,
                tbox=SourceRequest("owner/model", "commit", COMMIT, tbox.path),
                artifacts=(
                    ArtifactRequest(
                        "cqs",
                        SourceRequest(
                            "owner/model",
                            "commit",
                            COMMIT,
                            cqs.path,
                        ),
                    ),
                ),
            )
        )
    modules = tuple(
        ModuleSource(
            module_id=item.module_id,
            ontology_iri=item.ontology_iri,
            tbox=pinned[index * 2],
            artifacts=(ArtifactSource(role="cqs", source=pinned[index * 2 + 1]),),
        )
        for index, item in enumerate(configured)
    )
    build = build_snapshot(root_module_ids=("left", "right"), modules=modules)
    resolver = cached_resolver(pinned)
    resolver.cache.put_manifest(build.manifest)
    resolution_calls = []

    def resolve(**kwargs):
        resolution_calls.append(kwargs)
        return SimpleNamespace(build=build)

    monkeypatch.setattr(resolver, "resolve", resolve)
    monkeypatch.setattr(
        runtime, "SnapshotResolver", lambda source, *, bounded_executor: resolver
    )
    catalog = SnapshotCatalog(
        root_module_ids=("left", "right"), modules=tuple(configured)
    )
    return catalog, resolver, build, resolution_calls


@pytest.mark.asyncio
async def test_exact_catalogue_reads_only_selected_module_blob(monkeypatch):
    catalog, resolver, build, resolutions = _fixture(monkeypatch)
    reads = []
    original = resolver.read_manifest_source

    def read(source):
        reads.append(source.path)
        return original(source)

    monkeypatch.setattr(resolver, "read_manifest_source", read)
    loaded = await runtime.load_cq_catalogue(
        build.closure_sha256,
        ("right",),
        catalog=catalog,
        source_factory=lambda: None,
    )
    assert loaded.closure_sha256 == build.closure_sha256
    assert [module.module_id for module in loaded.modules] == ["right"]
    assert reads == ["right-cqs.json"]
    assert resolutions == []
    assert loaded.modules[0].source.commit_sha == COMMIT
    assert loaded.modules[0].questions[0].query == "ASK { ?s ?p ?o }"


@pytest.mark.asyncio
async def test_current_catalogue_resolves_once_and_lists_installed_modules(monkeypatch):
    catalog, _resolver, build, resolutions = _fixture(monkeypatch)
    loaded = await runtime.load_cq_catalogue(
        None,
        None,
        catalog=catalog,
        source_factory=lambda: None,
    )
    assert loaded.closure_sha256 == build.closure_sha256
    assert [module.module_id for module in loaded.modules] == ["left", "right"]
    assert len(resolutions) == 1


@pytest.mark.asyncio
async def test_exact_catalogue_rejects_wrong_hash_or_uninstalled_inventory(monkeypatch):
    catalog, _resolver, build, _ = _fixture(monkeypatch)
    with pytest.raises(ResourceNotFound) as failure:
        await runtime.load_cq_catalogue(
            "0" * 64,
            ("right",),
            catalog=catalog,
            source_factory=lambda: None,
        )
    assert failure.value.code == "not_found"
    changed = catalog.model_copy(update={"root_module_ids": ("left",)})
    with pytest.raises(ResourceNotFound) as failure:
        await runtime.load_cq_catalogue(
            build.closure_sha256,
            ("right",),
            catalog=changed,
            source_factory=lambda: None,
        )
    assert failure.value.code == "not_found"
