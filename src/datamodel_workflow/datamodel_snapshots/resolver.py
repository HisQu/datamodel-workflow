"""Assemble configured, verified sources into an immutable import closure."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Mapping

from .builder import SnapshotBuild, build_snapshot
from .content_cache import MongoSnapshotCache, SnapshotIntegrityError
from .models import ArtifactRole, ArtifactSource, ModuleSource, PinnedSource
from .source import Freshness, RefType, ResolvedRef, SnapshotSource


@dataclass(frozen=True)
class SourceRequest:
    repository: str
    ref_type: RefType
    ref_name: str
    path: str


@dataclass(frozen=True)
class ArtifactRequest:
    role: ArtifactRole
    source: SourceRequest


@dataclass(frozen=True)
class ModuleRequest:
    module_id: str
    ontology_iri: str
    tbox: SourceRequest
    artifacts: tuple[ArtifactRequest, ...] = ()
    ontology_declarations: tuple[str, ...] | None = None


@dataclass(frozen=True)
class SnapshotResolution:
    build: SnapshotBuild
    refs: tuple[ResolvedRef, ...]
    freshness: Freshness

    @property
    def closure_sha256(self) -> str:
        return self.build.closure_sha256


class SnapshotResolver:
    def __init__(self, source: SnapshotSource) -> None:
        self.source = source
        self.cache: MongoSnapshotCache = source.cache

    def resolve(
        self, *, root_module_ids: tuple[str, ...],
        modules: tuple[ModuleRequest, ...],
        import_map: Mapping[str, str] | None = None,
        allow_stale: bool = False,
    ) -> SnapshotResolution:
        """Resolve each ref once; every file read uses that verified commit."""
        refs: dict[tuple[str, RefType, str], ResolvedRef] = {}

        def load(request: SourceRequest) -> PinnedSource:
            key = (request.repository, request.ref_type, request.ref_name)
            if key not in refs:
                refs[key] = self.source.resolve_ref(
                    request.repository, request.ref_type, request.ref_name,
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
        build = build_snapshot(
            root_module_ids=root_module_ids, modules=inputs, import_map=import_map
        )
        self.cache.put_manifest(build.manifest)
        resolved = tuple(refs[key] for key in sorted(refs))
        return SnapshotResolution(
            build=build, refs=resolved,
            freshness="stale" if any(ref.freshness == "stale" for ref in resolved) else "verified",
        )

    def load(self, closure_sha256: str) -> SnapshotBuild | None:
        """Rebuild a recorded closure offline; fail closed on missing or changed bytes."""
        manifest = self.cache.get_manifest(closure_sha256)
        if manifest is None:
            return None

        def source(repository: str, commit_sha: str, path: str,
                   sha256: str, blob_sha: str) -> PinnedSource:
            pinned = self.cache.get_source(repository, commit_sha, path)
            if pinned is None or pinned.expected_blob_sha != blob_sha:
                raise SnapshotIntegrityError(f"Historical source missing or changed: {path}")
            # get_source verifies its own SHA-256; the manifest must agree too.
            if hashlib.sha256(pinned.content).hexdigest() != sha256:
                raise SnapshotIntegrityError(f"Historical manifest source hash mismatch: {path}")
            return pinned

        inputs = tuple(
            ModuleSource(
                module_id=module.module_id,
                ontology_iri=module.ontology_iri,
                ontology_declarations=module.ontology_declarations,
                tbox=source(
                    module.tbox.repository, module.tbox.commit_sha, module.tbox.path,
                    module.tbox.sha256, module.tbox.blob_sha,
                ),
                artifacts=tuple(
                    ArtifactSource(
                        role=artifact.role,
                        source=source(
                            artifact.source.repository, artifact.source.commit_sha,
                            artifact.source.path, artifact.source.sha256,
                            artifact.source.blob_sha,
                        ),
                    ) for artifact in module.artifacts
                ),
            ) for module in manifest.modules
        )
        import_map: dict[str, str] = {}
        for edge in manifest.import_edges:
            prior = import_map.setdefault(edge.imported_iri, edge.target_ontology_iri)
            if prior != edge.target_ontology_iri:
                raise SnapshotIntegrityError("Historical manifest has conflicting import mapping")
        rebuilt = build_snapshot(
            root_module_ids=manifest.root_module_ids, modules=inputs,
            import_map=import_map,
        )
        if rebuilt.manifest != manifest or rebuilt.closure_sha256 != closure_sha256:
            raise SnapshotIntegrityError("Historical closure does not match manifest")
        return rebuilt
