"""Pure construction of a pinned RDF import closure."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Mapping

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF

from .models import (
    ImportEdge,
    ManifestArtifact,
    ManifestModule,
    ManifestSource,
    ModuleSource,
    PinnedSource,
    SnapshotManifest,
    _iri,
    git_blob_sha,
    validate_ontology_declarations,
)


class SnapshotBuildError(ValueError):
    """A supplied pin, ontology identity, or import resolution is invalid."""


@dataclass(frozen=True)
class SnapshotBuild:
    manifest: SnapshotManifest
    graph: Graph  # Caller-owned derived graph; it is not part of the frozen identity.

    @property
    def closure_sha256(self) -> str:
        return self.manifest.closure_sha256


def _source_manifest(source: PinnedSource) -> ManifestSource:
    blob = git_blob_sha(source.content)
    if source.expected_blob_sha is not None and blob != source.expected_blob_sha:
        raise SnapshotBuildError(
            f"Git blob hash mismatch for {source.repository}@{source.commit_sha}:{source.path}"
        )
    return ManifestSource(
        repository=source.repository,
        commit_sha=source.commit_sha,
        path=source.path,
        sha256=hashlib.sha256(source.content).hexdigest(),
        blob_sha=blob,
    )


def _check_sources(modules: tuple[ModuleSource, ...]) -> None:
    content_by_pin: dict[tuple[str, str, str], bytes] = {}
    for module in modules:
        sources = (module.tbox, *(artifact.source for artifact in module.artifacts))
        seen_artifacts: set[tuple[str, str, str, str]] = set()
        for artifact in module.artifacts:
            source = artifact.source
            key = (artifact.role, source.repository, source.commit_sha, source.path)
            if key in seen_artifacts:
                raise SnapshotBuildError(
                    f"Module '{module.module_id}' has duplicate artifact {artifact.role} "
                    f"at {source.repository}@{source.commit_sha}:{source.path}"
                )
            seen_artifacts.add(key)
        for source in sources:
            pin = (source.repository, source.commit_sha, source.path)
            prior = content_by_pin.setdefault(pin, source.content)
            if prior != source.content:
                raise SnapshotBuildError(
                    f"Module '{module.module_id}' supplies inconsistent bytes for "
                    f"{source.repository}@{source.commit_sha}:{source.path}"
                )
            _source_manifest(source)


def _parse_module(module: ModuleSource) -> tuple[Graph, bool, tuple[str, ...]]:
    try:
        text = module.tbox.content.decode("utf-8")
    except UnicodeError as error:
        raise SnapshotBuildError(
            f"Module '{module.module_id}' TBox is not UTF-8: {module.tbox.path}"
        ) from error
    try:
        # The configured ontology IRI is the stable base when Turtle omits @base.
        # Separate Graph parses keep Turtle blank-node labels document-local.
        graph = Graph().parse(data=text, format="turtle", publicID=module.ontology_iri)
    except Exception as error:
        raise SnapshotBuildError(
            f"Module '{module.module_id}' TBox is not valid Turtle: {module.tbox.path}"
        ) from error

    declared = set(graph.subjects(RDF.type, OWL.Ontology))
    configured = validate_ontology_declarations(module.ontology_iri, module.ontology_declarations)
    expected = {URIRef(iri) for iri in configured or (module.ontology_iri,)}
    if (declared or configured is not None) and declared != expected:
        raise SnapshotBuildError(
            f"Module '{module.module_id}' declares ontology {sorted(map(str, declared))}; "
            f"expected {sorted(map(str, expected))}"
        )
    imports: set[str] = set()
    for subject, imported in graph.subject_objects(OWL.imports):
        if subject not in expected:
            raise SnapshotBuildError(
                f"Module '{module.module_id}' has owl:imports on {subject!s}; "
                f"expected ontology declarations {sorted(map(str, expected))}"
            )
        if not isinstance(imported, URIRef):
            raise SnapshotBuildError(
                f"Module '{module.module_id}' has a non-IRI owl:imports value {imported!s}"
            )
        imports.add(str(imported))
    return graph, bool(declared), tuple(sorted(imports))


def _manifest_module(module: ModuleSource, declaration_present: bool) -> ManifestModule:
    artifacts = tuple(
        sorted(
            (
                ManifestArtifact(role=artifact.role, source=_source_manifest(artifact.source))
                for artifact in module.artifacts
            ),
            key=lambda item: (
                item.role,
                item.source.repository,
                item.source.commit_sha,
                item.source.path,
            ),
        )
    )
    return ManifestModule(
        module_id=module.module_id,
        ontology_iri=module.ontology_iri,
        declaration_present=declaration_present,
        tbox=_source_manifest(module.tbox),
        artifacts=artifacts,
        ontology_declarations=validate_ontology_declarations(
            module.ontology_iri, module.ontology_declarations,
        ),
    )


def build_snapshot(
    *,
    root_module_ids: tuple[str, ...],
    modules: tuple[ModuleSource, ...],
    import_map: Mapping[str, str] | None = None,
) -> SnapshotBuild:
    """Resolve only configured imports, producing a sorted content-addressed manifest.

    No source is fetched and RDFLib's Turtle parser does not dereference owl:imports.
    """
    if not isinstance(root_module_ids, tuple) or not root_module_ids:
        raise SnapshotBuildError("root_module_ids must be a nonempty tuple")
    if not isinstance(modules, tuple) or any(
        not isinstance(module, ModuleSource) for module in modules
    ):
        raise SnapshotBuildError("modules must be a tuple of ModuleSource")
    if any(not isinstance(root, str) for root in root_module_ids):
        raise SnapshotBuildError("root_module_ids must contain strings")
    if len(root_module_ids) != len(set(root_module_ids)):
        raise SnapshotBuildError("root_module_ids contains duplicates")

    by_id: dict[str, ModuleSource] = {}
    by_iri: dict[str, ModuleSource] = {}
    declaration_owners: dict[str, str] = {}
    for module in modules:
        if module.module_id in by_id:
            raise SnapshotBuildError(f"Duplicate module ID '{module.module_id}'")
        if module.ontology_iri in by_iri:
            raise SnapshotBuildError(f"Duplicate ontology IRI '{module.ontology_iri}'")
        declarations = validate_ontology_declarations(
            module.ontology_iri, module.ontology_declarations,
        ) or (module.ontology_iri,)
        for declaration in declarations:
            prior = declaration_owners.setdefault(declaration, module.module_id)
            if prior != module.module_id:
                raise SnapshotBuildError(
                    f"Ontology declaration '{declaration}' belongs to both '{prior}' "
                    f"and '{module.module_id}'"
                )
        by_id[module.module_id] = module
        by_iri[module.ontology_iri] = module
    _check_sources(modules)

    aliases: dict[str, str] = {}
    if import_map is not None:
        if not isinstance(import_map, Mapping):
            raise SnapshotBuildError("import_map must map exact IRI strings to canonical IRIs")
        for requested, target_iri in import_map.items():
            if not isinstance(requested, str) or not isinstance(target_iri, str):
                raise SnapshotBuildError("import_map keys and values must be IRI strings")
            try:
                _iri(requested)
                _iri(target_iri)
            except ValueError as error:
                raise SnapshotBuildError(f"Invalid import_map IRI: {error}") from error
            if requested in by_iri and requested != target_iri:
                raise SnapshotBuildError(
                    f"Ambiguous import mapping for canonical IRI '{requested}'"
                )
            aliases[requested] = target_iri

    for root_id in root_module_ids:
        if root_id not in by_id:
            raise SnapshotBuildError(f"Unknown root module '{root_id}'")

    combined = Graph()
    visited: set[str] = set()
    pending = list(reversed(root_module_ids))
    manifest_modules: list[ManifestModule] = []
    edges: list[ImportEdge] = []
    while pending:
        module_id = pending.pop()
        if module_id in visited:
            continue
        visited.add(module_id)
        module = by_id[module_id]
        graph, declared, imports = _parse_module(module)
        combined += graph
        manifest_modules.append(_manifest_module(module, declared))
        for imported in imports:
            canonical = aliases.get(imported, imported)
            target = by_iri.get(canonical)
            if target is None:
                raise SnapshotBuildError(
                    f"Module '{module_id}' import '{imported}' has no configured "
                    f"canonical module for '{canonical}'"
                )
            edges.append(
                ImportEdge(
                    module_id=module_id,
                    imported_iri=imported,
                    target_module_id=target.module_id,
                    target_ontology_iri=target.ontology_iri,
                )
            )
            if target.module_id not in visited:
                pending.append(target.module_id)

    manifest = SnapshotManifest(
        root_module_ids=tuple(sorted(root_module_ids)),
        modules=tuple(sorted(manifest_modules, key=lambda item: item.module_id)),
        import_edges=tuple(
            sorted(
                edges,
                key=lambda edge: (edge.module_id, edge.imported_iri, edge.target_module_id),
            )
        ),
    )
    return SnapshotBuild(manifest=manifest, graph=combined)
