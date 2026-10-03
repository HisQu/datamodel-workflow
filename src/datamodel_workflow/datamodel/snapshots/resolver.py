"""Assemble configured, verified sources into an immutable import closure."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any, cast
from collections.abc import Mapping

from rdflib import Graph, URIRef
from rdflib.namespace import OWL

from datamodel_workflow.datamodel.snapshots.builder import (
    DISCOVERY_VERSION,
    SnapshotBuild,
    build_snapshot,
    reachable_git_modules,
)
from datamodel_workflow.datamodel.snapshots.errors import SnapshotIntegrityError
from datamodel_workflow.datamodel.snapshots.linked_data import (
    LinkedDataDiscovery,
    LinkedDataDocument,
    LinkedDataResolution,
    discover_linked_data,
)
from datamodel_workflow.datamodel.snapshots.ports import (
    HttpRdfResponse,
    LinkedDataPolicy,
    LinkedDataReader,
    SourceReader,
    ContentStore,
    Freshness,
    ResolvedRef,
)
from datamodel_workflow.datamodel.snapshots.errors import LinkedDataRetrievalError
from datamodel_workflow.datamodel.snapshots.models import (
    ArtifactSource,
    ModuleRequest,
    SourceRequest,
    ManifestSource,
    ModuleSource,
    PinnedSource,
    SnapshotManifest,
)
from datamodel_workflow.core.context import RefType
from datamodel_workflow.core.errors import stored_data_errors


@dataclass(frozen=True)
class SnapshotResolution:
    build: SnapshotBuild
    refs: tuple[ResolvedRef, ...]
    freshness: Freshness

    @property
    def closure_sha256(self) -> str:
        return self.build.closure_sha256


class SnapshotResolver:
    def __init__(
        self,
        source: SourceReader,
        *,
        content_store: ContentStore,
        linked_data_reader: LinkedDataReader,
        bounded_executor: BoundedExecutor,
    ) -> None:
        self.bounded_executor = bounded_executor
        self.source = source
        self.cache = content_store
        self.linked_data_reader = linked_data_reader

    def resolve(
        self,
        *,
        root_module_ids: tuple[str, ...],
        modules: tuple[ModuleRequest, ...],
        import_map: Mapping[str, str] | None = None,
        allow_stale: bool = False,
        linked_data_policy: LinkedDataPolicy | None = None,
        linked_data_reader: LinkedDataReader | None = None,
    ) -> SnapshotResolution:
        """Resolve each ref once; every file read uses that verified commit."""
        refs: dict[tuple[str, RefType, str], ResolvedRef] = {}

        def load(request: SourceRequest) -> PinnedSource:
            key = (request.repository, request.ref_type, request.ref_name)
            if key not in refs:
                refs[key] = self.source.resolve_ref(
                    request.repository,
                    request.ref_type,
                    request.ref_name,
                    allow_stale=allow_stale,
                )
            pinned = self.source.read_pinned_file(
                request.repository, refs[key].commit_sha, request.path
            )
            return pinned

        inputs = tuple(
            ModuleSource(
                module_id=module.module_id,
                ontology_iri=module.ontology_iri,
                ontology_declarations=module.ontology_declarations,
                tbox=load(module.tbox),
                artifacts=tuple(
                    ArtifactSource(role=artifact.role, source=load(artifact.source))
                    for artifact in module.artifacts
                ),
            )
            for module in modules
        )
        resolved_refs = tuple(refs[key] for key in sorted(refs))
        freshness: Freshness = (
            "stale"
            if any(ref.freshness == "stale" for ref in resolved_refs)
            else "verified"
        )
        discovery_key: str | None = None
        if (
            linked_data_policy is not None
            and linked_data_policy.enabled
            and linked_data_policy.refresh_seconds > 0
        ):
            source_inventory = [
                (
                    module.module_id,
                    module.ontology_iri,
                    module.ontology_declarations,
                    tuple(
                        (
                            role,
                            item.repository,
                            item.commit_sha,
                            item.path,
                            hashlib.sha256(item.content).hexdigest(),
                        )
                        for role, item in (
                            ("tbox", module.tbox),
                            *(
                                (artifact.role, artifact.source)
                                for artifact in module.artifacts
                            ),
                        )
                    ),
                )
                for module in inputs
            ]
            payload = json.dumps(
                {
                    "roots": sorted(root_module_ids),
                    "sources": sorted(source_inventory),
                    "import_map": sorted((import_map or {}).items()),
                    "policy": linked_data_policy.recorded_policy(),
                    "discovery_version": DISCOVERY_VERSION,
                    "bucket": int(time.time() // linked_data_policy.refresh_seconds),
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            discovery_key = hashlib.sha256(payload).hexdigest()
            cached_sha = self.cache.get_recent_discovery(discovery_key)
            if cached_sha is not None:
                cached = self.load(cached_sha)
                if cached is None:
                    raise SnapshotIntegrityError("Recent Linked Data manifest missing")
                return SnapshotResolution(
                    build=cached, refs=resolved_refs, freshness=freshness
                )
        linked_data: LinkedDataDiscovery | None = None
        if linked_data_policy is not None and linked_data_policy.enabled:
            linked_data = self._discover_linked_data(
                root_module_ids,
                inputs,
                import_map,
                linked_data_policy,
                linked_data_reader,
            )
            for document in linked_data.documents:
                self.cache.put_linked_blob(document.raw)
                self.cache.put_linked_blob(document.canonical_turtle)
        build = build_snapshot(
            root_module_ids=root_module_ids,
            modules=inputs,
            import_map=import_map,
            linked_data=linked_data,
            linked_data_policy=linked_data_policy,
        )
        self.cache.put_manifest(build.manifest)
        if discovery_key is not None:
            self.cache.put_recent_discovery(discovery_key, build.closure_sha256)
        return SnapshotResolution(
            build=build,
            refs=resolved_refs,
            freshness=freshness,
        )

    def _discover_linked_data(
        self,
        root_module_ids: tuple[str, ...],
        inputs: tuple[ModuleSource, ...],
        import_map: Mapping[str, str] | None,
        linked_data_policy: LinkedDataPolicy,
        linked_data_reader: LinkedDataReader | None,
    ) -> LinkedDataDiscovery:
        """Traverse external imports within one shared transport and time budget."""
        by_iri = {module.ontology_iri: module for module in inputs}
        external_imports: set[str] = set()
        responses: dict[str, HttpRdfResponse] = {}
        total_bytes = 0
        attempts = 0
        started = time.monotonic()
        reader = linked_data_reader or self.linked_data_reader

        def bounded_reader(url: str, policy: LinkedDataPolicy) -> HttpRdfResponse:
            nonlocal attempts, total_bytes
            if url in responses:
                return responses[url]
            if time.monotonic() - started > policy.max_total_seconds:
                raise LinkedDataRetrievalError("Linked Data total deadline reached")
            if attempts >= policy.max_attempts:
                raise LinkedDataRetrievalError("Linked Data attempt limit reached")
            attempts += 1
            response = reader(url, policy)
            if (
                len(responses) >= policy.max_documents
                or total_bytes + len(response.raw) > policy.max_total_bytes
            ):
                raise LinkedDataRetrievalError("Linked Data document budget reached")
            responses[url] = response
            total_bytes += len(response.raw)
            return response

        prior_git_ids: set[str] = set()
        while True:
            if time.monotonic() - started > linked_data_policy.max_total_seconds:
                raise SnapshotIntegrityError("Linked Data total deadline reached")
            selected = reachable_git_modules(
                root_module_ids,
                inputs,
                import_map,
                external_imports,
            )
            root_graph = Graph()
            for _, graph, _, _ in selected:
                root_graph += graph
            linked_data = discover_linked_data(
                root_graph,
                owned_ontology_iris=tuple(by_iri),
                import_map=import_map or {},
                policy=linked_data_policy,
                reader=bounded_reader,
                bounded_executor=self.bounded_executor,
            )
            for document in linked_data.documents:
                graph = Graph().parse(data=document.canonical_turtle, format="nt")
                external_imports.update(
                    str(iri)
                    for iri in graph.objects(None, OWL.imports)
                    if isinstance(iri, URIRef)
                )
            git_ids = {
                module.module_id
                for module, _, _, _ in reachable_git_modules(
                    root_module_ids,
                    inputs,
                    import_map,
                    external_imports,
                )
            }
            if git_ids == {module.module_id for module, _, _, _ in selected}:
                break
            if git_ids == prior_git_ids:
                raise SnapshotIntegrityError(
                    "Linked Data Git traversal did not converge"
                )
            prior_git_ids = git_ids
        return linked_data

    def load(self, closure_sha256: str) -> SnapshotBuild | None:
        """Rebuild a recorded closure offline; fail closed on missing or changed bytes."""
        manifest = self.cache.get_manifest(closure_sha256)
        if manifest is None:
            return None

        def source(item: ManifestSource) -> PinnedSource:
            content = self.read_manifest_source(item)
            return PinnedSource(
                repository=item.repository,
                commit_sha=item.commit_sha,
                path=item.path,
                content=content,
                expected_blob_sha=item.blob_sha,
            )

        with stored_data_errors():
            inputs = tuple(
                ModuleSource(
                    module_id=module.module_id,
                    ontology_iri=module.ontology_iri,
                    ontology_declarations=module.ontology_declarations,
                    tbox=source(module.tbox),
                    artifacts=tuple(
                        ArtifactSource(
                            role=artifact.role,
                            source=source(artifact.source),
                        )
                        for artifact in module.artifacts
                    ),
                )
                for module in manifest.modules
            )
            import_map: dict[str, str] = {}
            for edge in manifest.import_edges:
                prior = import_map.setdefault(
                    edge.imported_iri, edge.target_ontology_iri
                )
                if prior != edge.target_ontology_iri:
                    raise SnapshotIntegrityError(
                        "Historical manifest has conflicting import mapping"
                    )
            if manifest.linked_data is not None:
                for resolution in manifest.linked_data.resolutions:
                    if (
                        resolution.kind != "import"
                        or resolution.target_ontology_iri is None
                    ):
                        continue
                    prior = import_map.setdefault(
                        resolution.iri, resolution.target_ontology_iri
                    )
                    if prior != resolution.target_ontology_iri:
                        raise SnapshotIntegrityError(
                            "Historical linked import mapping conflicts"
                        )
            linked_data: LinkedDataDiscovery | None = None
            if manifest.linked_data is not None:
                documents = []
                for item in manifest.linked_data.documents:
                    raw = self.cache.get_linked_blob(item.raw_sha256)
                    canonical = self.cache.get_linked_blob(item.canonical_sha256)
                    if raw is None or canonical is None:
                        raise SnapshotIntegrityError(
                            f"Historical linked-data missing: {item.final_url}"
                        )
                    documents.append(
                        LinkedDataDocument(
                            requested_url=item.requested_url,
                            final_url=item.final_url,
                            media_type=item.media_type,
                            rdf_format=item.rdf_format,
                            raw=raw,
                            raw_sha256=item.raw_sha256,
                            canonical_turtle=canonical,
                            canonical_sha256=item.canonical_sha256,
                            ontology_iris=item.ontology_iris,
                        )
                    )
                linked_data = LinkedDataDiscovery(
                    documents=tuple(documents),
                    resolutions=tuple(
                        LinkedDataResolution(
                            iri=item.iri,
                            kind=item.kind,
                            status=item.status,
                            document_sha256=item.document_sha256,
                            detail=item.detail,
                        )
                        for item in manifest.linked_data.resolutions
                    ),
                )
            rebuilt = build_snapshot(
                root_module_ids=manifest.root_module_ids,
                modules=inputs,
                import_map=import_map,
                linked_data=linked_data,
                linked_data_policy=LinkedDataPolicy(
                    **cast(dict[str, Any], manifest.linked_data.policy)
                )
                if manifest.linked_data is not None
                else None,
                linked_data_canonicalizer=manifest.linked_data.canonicalizer
                if manifest.linked_data is not None
                else None,
                linked_data_discovery_version=manifest.linked_data.discovery_version
                if manifest.linked_data is not None
                else None,
            )
        if rebuilt.manifest != manifest or rebuilt.closure_sha256 != closure_sha256:
            raise SnapshotIntegrityError("Historical closure does not match manifest")
        return rebuilt

    def read_manifest_source(self, item: ManifestSource) -> bytes:
        """Read one exact Git artifact from cache, with manifest integrity checks."""
        pinned = self.cache.get_source(item.repository, item.commit_sha, item.path)
        if pinned is None or pinned.expected_blob_sha != item.blob_sha:
            raise SnapshotIntegrityError(
                f"Historical source missing or changed: {item.path}"
            )
        if hashlib.sha256(pinned.content).hexdigest() != item.sha256:
            raise SnapshotIntegrityError(
                f"Historical manifest source hash mismatch: {item.path}"
            )
        return pinned.content

    def dependency_inputs(
        self, manifest: SnapshotManifest
    ) -> tuple[tuple[str, bytes, str], ...]:
        """Read-only canonical RDF inputs; URL identities never become owned paths."""
        if manifest.linked_data is None:
            return ()
        result = []
        for item in manifest.linked_data.documents:
            content = self.cache.get_linked_blob(item.canonical_sha256)
            if content is None:
                raise SnapshotIntegrityError(
                    f"Historical linked-data missing: {item.final_url}"
                )
            result.append((item.final_url, content, item.canonical_sha256))
        return tuple(result)
