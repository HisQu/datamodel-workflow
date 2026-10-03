"""Read-only Linked Data dependencies share the immutable snapshot identity."""

from __future__ import annotations
from tests.support.snapshots import no_linked_data

from datamodel_workflow.runtime.bounded_execution import run_bounded

import hashlib

import pytest
from rdflib import OWL, RDF, URIRef

from datamodel_workflow.datamodel.snapshots.models import ModuleSource, PinnedSource
from datamodel_workflow.datamodel.snapshots.builder import build_snapshot
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from datamodel_workflow.runtime.snapshot_content_cache import MongoSnapshotCache
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from datamodel_workflow.datamodel.snapshots.ports import HttpRdfResponse
from datamodel_workflow.datamodel.snapshots.ports import LinkedDataPolicy
from datamodel_workflow.datamodel.snapshots.linked_data import (
    LinkedDataDiscovery,
    LinkedDataDocument,
    LinkedDataResolution,
)
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
from datamodel_workflow.datamodel.snapshots.models import ModuleRequest, SourceRequest
from datamodel_workflow.datamodel.snapshots.ports import ResolvedRef
from tests.support.snapshots import Collection


REPO = "HisQu/Example"
COMMIT = "a" * 40
OWN = "https://project.test/ontology"
TERM = "https://vocabulary.test/terms#Concept"
IMPORT = "https://vocabulary.test/import"
CHILD = "https://vocabulary.test/child"


class GitSource:
    def __init__(
        self,
        cache: MongoSnapshotCache,
        content: bytes,
        others: dict[str, bytes] | None = None,
    ) -> None:
        self.cache = cache
        self.content = content
        self.others = others or {}

    def resolve_ref(
        self,
        repository: str,
        ref_type: str,
        ref_name: str,
        *,
        allow_stale: bool = False,
    ) -> ResolvedRef:
        return ResolvedRef(repository, ref_type, ref_name, COMMIT, "verified")

    def read_pinned_file(
        self, repository: str, commit_sha: str, path: str
    ) -> PinnedSource:
        source = PinnedSource(
            repository=repository,
            commit_sha=commit_sha,
            path=path,
            content=self.others.get(path, self.content),
        )
        self.cache.put_source(source)
        return source


def _store() -> MongoSnapshotCache:
    return MongoSnapshotCache(
        refs=Collection(), blobs=Collection(), manifests=Collection()
    )


def _request() -> ModuleRequest:
    return ModuleRequest("own", OWN, SourceRequest(REPO, "commit", COMMIT, "own.ttl"))


def _source(content: bytes) -> ModuleSource:
    return ModuleSource(
        module_id="own",
        ontology_iri=OWN,
        tbox=PinnedSource(
            repository=REPO, commit_sha=COMMIT, path="own.ttl", content=content
        ),
    )


def _reader(documents: dict[str, bytes]):
    def read(url: str, policy: LinkedDataPolicy) -> HttpRdfResponse:
        return HttpRdfResponse(url, url, "text/turtle", "turtle", documents[url])

    return read


def test_disabled_policy_uses_current_manifest_and_dynamic_term_uses_no_catalog_entry():
    own = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        f"<{OWN}> a owl:Ontology .\n"
        f"<https://project.test/Local> a owl:Class; rdfs:subClassOf <{TERM}> .\n"
    ).encode()
    store = _store()
    resolver = SnapshotResolver(
        GitSource(store, own),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    request = _request()
    baseline = resolver.resolve(root_module_ids=("own",), modules=(request,))
    assert baseline.build.manifest.schema_version == 2
    assert baseline.build.manifest.linked_data is None
    assert (
        baseline.closure_sha256
        == build_snapshot(
            root_module_ids=("own",), modules=(_source(own),)
        ).closure_sha256
    )
    assert SnapshotCatalog(
        root_module_ids=("own",), modules=(request,)
    ).allows_manifest(baseline.build.manifest)

    external = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n<{TERM}> a owl:Class .\n"
    ).encode()
    policy = LinkedDataPolicy(enabled=True)
    resolved = resolver.resolve(
        root_module_ids=("own",),
        modules=(request,),
        linked_data_policy=policy,
        linked_data_reader=_reader({"https://vocabulary.test/terms": external}),
    )
    assert resolved.build.manifest.schema_version == 2
    assert resolved.closure_sha256 != baseline.closure_sha256
    assert (URIRef(TERM), RDF.type, OWL.Class) in resolved.build.graph
    assert resolved.build.manifest.linked_data is not None
    assert resolved.build.manifest.linked_data.resolutions[0].iri == TERM
    assert resolved.build.manifest.linked_data.resolutions[0].status == "resolved"
    catalog = SnapshotCatalog(
        root_module_ids=("own",), modules=(request,), linked_data=policy
    )
    assert catalog.allows_manifest(resolved.build.manifest)
    assert not SnapshotCatalog(
        root_module_ids=("own",), modules=(request,)
    ).allows_manifest(resolved.build.manifest)
    assert resolved.build.manifest.ontology_source_hashes[
        "https://vocabulary.test/terms"
    ] == (resolved.build.manifest.linked_data.documents[0].canonical_sha256)
    assert catalog.allows_manifest(baseline.build.manifest)

    def forbidden(url: str, policy: LinkedDataPolicy) -> HttpRdfResponse:
        pytest.fail("recent exact discovery should be reused without external fetch")

    repeated = resolver.resolve(
        root_module_ids=("own",),
        modules=(request,),
        linked_data_policy=policy,
        linked_data_reader=forbidden,
    )
    assert repeated.closure_sha256 == resolved.closure_sha256


def test_configured_document_source_changes_identity_and_replays_offline():
    own = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        f"<{OWN}> a owl:Ontology .\n"
        f"<https://project.test/Local> a owl:Class; rdfs:subClassOf <{TERM}> .\n"
    ).encode()
    external = f"<{TERM}> a <http://www.w3.org/2002/07/owl#Class> .".encode()
    store = _store()
    resolver = SnapshotResolver(
        GitSource(store, own),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    document_iri = "https://vocabulary.test/terms"
    source_url = "https://raw.example.org/exact/schema.rdf"
    policy = LinkedDataPolicy(
        enabled=True, document_sources=((document_iri, source_url),)
    )
    mapped = resolver.resolve(
        root_module_ids=("own",),
        modules=(_request(),),
        linked_data_policy=policy,
        linked_data_reader=_reader({source_url: external}),
    )
    assert mapped.build.manifest.linked_data is not None
    linked = mapped.build.manifest.linked_data
    assert linked.policy["document_sources"] == {document_iri: source_url}
    assert linked.documents[0].requested_url == source_url
    assert linked.resolutions[0].iri == TERM
    assert linked.resolutions[0].status == "resolved"
    replay = resolver.load(mapped.closure_sha256)
    assert replay is not None and replay.manifest == mapped.build.manifest

    original = resolver.resolve(
        root_module_ids=("own",),
        modules=(_request(),),
        linked_data_policy=LinkedDataPolicy(enabled=True),
        linked_data_reader=_reader({document_iri: external}),
    )
    assert original.closure_sha256 != mapped.closure_sha256
    assert original.build.manifest.linked_data is not None
    assert "document_sources" not in original.build.manifest.linked_data.policy


def test_transitive_imports_replay_offline_and_detect_blob_tampering():
    own = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{OWN}> a owl:Ontology; owl:imports <{IMPORT}> .\n"
    ).encode()
    external = {
        IMPORT: (
            f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            f"<{IMPORT}> a owl:Ontology; owl:imports <{CHILD}> .\n"
        ).encode(),
        CHILD: (
            f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            f"<{CHILD}> a owl:Ontology .\n"
            f"<https://vocabulary.test/child#Class> a owl:Class .\n"
        ).encode(),
    }
    store = _store()
    resolver = SnapshotResolver(
        GitSource(store, own),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    resolved = resolver.resolve(
        root_module_ids=("own",),
        modules=(_request(),),
        linked_data_policy=LinkedDataPolicy(enabled=True),
        linked_data_reader=_reader(external),
    )
    manifest = resolved.build.manifest
    assert manifest.linked_data is not None
    assert len(manifest.linked_data.documents) == 2
    assert {
        item.iri for item in manifest.linked_data.resolutions if item.kind == "import"
    } == {IMPORT, CHILD}
    assert (
        URIRef("https://vocabulary.test/child#Class"),
        RDF.type,
        OWL.Class,
    ) in resolved.build.graph
    replay = resolver.load(resolved.closure_sha256)
    assert replay is not None and replay.manifest == manifest
    dependencies = resolver.dependency_inputs(manifest)
    assert len(dependencies) == 2
    assert all(
        hashlib.sha256(content).hexdigest() == sha for _, content, sha in dependencies
    )
    first = manifest.linked_data.documents[0]
    store.blobs.data[f"linked-data:{first.canonical_sha256}"]["content"] = b"tampered"
    with pytest.raises(SnapshotIntegrityError):
        resolver.load(resolved.closure_sha256)
    assert (
        store.blobs.data[f"linked-data:{first.canonical_sha256}"]["content"]
        == b"tampered"
    )
    assert store.get_manifest(resolved.closure_sha256) == manifest


def test_forged_resolution_cannot_claim_an_undeclared_exact_term():
    own = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n<{OWN}> a owl:Ontology .\n"
    ).encode()
    raw = b"<https://vocabulary.test/other> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://www.w3.org/2002/07/owl#Class> .\n"
    sha = hashlib.sha256(raw).hexdigest()
    discovery = LinkedDataDiscovery(
        documents=(
            LinkedDataDocument(
                "https://vocabulary.test/terms",
                "https://vocabulary.test/terms",
                "application/n-triples",
                "nt",
                raw,
                sha,
                raw,
                sha,
                (),
            ),
        ),
        resolutions=(
            LinkedDataResolution(
                TERM, "term", "resolved", sha, "forged exact declaration"
            ),
        ),
    )
    with pytest.raises(SnapshotIntegrityError):
        build_snapshot(
            root_module_ids=("own",), modules=(_source(own),), linked_data=discovery
        )
    assert discovery.documents[0].canonical_turtle == raw
    assert (
        discovery.resolutions[0].iri == TERM
        and discovery.resolutions[0].document_sha256 == sha
    )
    assert (URIRef(TERM), RDF.type, OWL.Class) not in build_snapshot(
        root_module_ids=("own",),
        modules=(_source(own),),
    ).graph


def test_explicit_external_import_alias_is_frozen_for_offline_replay():
    alias = "https://vocabulary.test/legacy"
    own = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{OWN}> a owl:Ontology; owl:imports <{alias}> .\n"
    ).encode()
    external = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{IMPORT}> a owl:Ontology .\n"
    ).encode()
    store = _store()
    resolver = SnapshotResolver(
        GitSource(store, own),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    policy = LinkedDataPolicy(enabled=True)
    catalog = SnapshotCatalog(
        root_module_ids=("own",),
        modules=(_request(),),
        import_map={alias: IMPORT},
        linked_data=policy,
    )
    result = resolver.resolve(
        root_module_ids=catalog.root_module_ids,
        modules=catalog.modules,
        import_map=catalog.import_map,
        linked_data_policy=policy,
        linked_data_reader=_reader({IMPORT: external}),
    )
    assert catalog.allows_manifest(result.build.manifest)
    assert result.build.manifest.linked_data is not None
    assert (
        result.build.manifest.linked_data.resolutions[0].target_ontology_iri == IMPORT
    )
    assert resolver.load(result.closure_sha256) is not None


def test_http_import_activates_only_reached_git_module_and_its_external_imports():
    git_b = "https://project.test/b"
    unrelated = "https://project.test/unrelated"
    own = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{OWN}> a owl:Ontology; owl:imports <{IMPORT}> .\n"
    ).encode()
    b = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{git_b}> a owl:Ontology; owl:imports <{CHILD}> .\n"
        f"<{git_b}#Term> a owl:Class .\n"
    ).encode()
    c = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{unrelated}> a owl:Ontology .\n"
    ).encode()
    x = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"<{IMPORT}> a owl:Ontology; owl:imports <{git_b}> .\n"
    ).encode()
    y = (
        f"@prefix owl: <http://www.w3.org/2002/07/owl#> .\n<{CHILD}> a owl:Ontology .\n"
    ).encode()
    store = _store()
    resolver = SnapshotResolver(
        GitSource(store, own, {"b.ttl": b, "c.ttl": c}),
        content_store=store,
        linked_data_reader=no_linked_data,
        bounded_executor=run_bounded,
    )
    requests = (
        _request(),
        ModuleRequest("b", git_b, SourceRequest(REPO, "commit", COMMIT, "b.ttl")),
        ModuleRequest("c", unrelated, SourceRequest(REPO, "commit", COMMIT, "c.ttl")),
    )
    calls: list[str] = []
    raw_reader = _reader({IMPORT: x, CHILD: y})

    def counting_reader(url: str, policy: LinkedDataPolicy) -> HttpRdfResponse:
        calls.append(url)
        return raw_reader(url, policy)

    result = resolver.resolve(
        root_module_ids=("own",),
        modules=requests,
        linked_data_policy=LinkedDataPolicy(enabled=True),
        linked_data_reader=counting_reader,
    )
    assert {module.module_id for module in result.build.manifest.modules} == {
        "own",
        "b",
    }
    assert result.build.manifest.linked_data is not None
    assert {doc.final_url for doc in result.build.manifest.linked_data.documents} == {
        IMPORT,
        CHILD,
    }
    assert result.build.manifest.linked_data.git_import_edges[0].target_module_id == "b"
    assert calls.count(IMPORT) == 1
    assert resolver.load(result.closure_sha256) is not None
