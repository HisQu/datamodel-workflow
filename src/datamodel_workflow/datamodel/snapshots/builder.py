"""Pure construction of a pinned RDF import closure."""

from __future__ import annotations

import hashlib
from collections.abc import Collection, Mapping
from dataclasses import dataclass

import rdflib
from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF
from rdflib.exceptions import ParserError
from rdflib.plugins.parsers.notation3 import BadSyntax

from datamodel_workflow.datamodel.snapshots.errors import (
    SnapshotBuildError as SnapshotBuildError,
    SnapshotIntegrityError,
)

from datamodel_workflow.rdf.graphs import declared_terms
from datamodel_workflow.datamodel.snapshots.linked_data import LinkedDataDiscovery
from datamodel_workflow.datamodel.snapshots.ports import LinkedDataPolicy
from datamodel_workflow.datamodel.snapshots.models import (
    ImportEdge,
    ManifestArtifact,
    ManifestLinkedData,
    ManifestLinkedDocument,
    ManifestLinkedGitEdge,
    ManifestLinkedResolution,
    ManifestModule,
    ManifestSource,
    ModuleSource,
    PinnedSource,
    SnapshotManifest,
    validated_ontology_iri,
    git_blob_sha,
    validate_ontology_declarations,
)


DISCOVERY_VERSION = "linked-data-snapshot-2"


def reachable_git_modules(
    root_module_ids: tuple[str, ...],
    modules: tuple[ModuleSource, ...],
    import_map: Mapping[str, str] | None,
    external_imports: Collection[str] = (),
) -> tuple[tuple[ModuleSource, Graph, bool, tuple[str, ...]], ...]:
    """Parse each reachable Git module once; leave external imports to the caller."""
    by_id = {module.module_id: module for module in modules}
    by_iri = {module.ontology_iri: module for module in modules}
    if len(by_id) != len(modules):
        raise SnapshotBuildError(
            "Duplicate module ID", code="snapshot.module.id_duplicate"
        )
    if len(by_iri) != len(modules):
        raise SnapshotBuildError(
            "Duplicate ontology IRI", code="snapshot.module.ontology_iri_duplicate"
        )
    selected = []
    seen: set[str] = set()
    pending = list(reversed(root_module_ids))
    for imported in sorted(external_imports):
        target = by_iri.get((import_map or {}).get(imported, imported))
        if target is not None:
            pending.append(target.module_id)
    while pending:
        module_id = pending.pop()
        if module_id in seen:
            continue
        if module_id not in by_id:
            raise SnapshotBuildError(
                f"Unknown root module '{module_id}'", code="snapshot.root.unknown"
            )
        seen.add(module_id)
        module = by_id[module_id]
        graph, declared, imports = _parse_module(module)
        selected.append((module, graph, declared, imports))
        for imported in imports:
            target = by_iri.get((import_map or {}).get(imported, imported))
            if target is not None and target.module_id not in seen:
                pending.append(target.module_id)
    return tuple(selected)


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
        raise SnapshotIntegrityError(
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
                    f"at {source.repository}@{source.commit_sha}:{source.path}",
                    code="snapshot.module.artifact_duplicate",
                )
            seen_artifacts.add(key)
        for source in sources:
            pin = (source.repository, source.commit_sha, source.path)
            prior = content_by_pin.setdefault(pin, source.content)
            if prior != source.content:
                raise SnapshotIntegrityError(
                    f"Module '{module.module_id}' supplies inconsistent bytes for "
                    f"{source.repository}@{source.commit_sha}:{source.path}"
                )
            _source_manifest(source)


def _parse_module(module: ModuleSource) -> tuple[Graph, bool, tuple[str, ...]]:
    try:
        text = module.tbox.content.decode("utf-8")
    except UnicodeError as error:
        raise SnapshotBuildError(
            f"Module '{module.module_id}' TBox is not UTF-8: {module.tbox.path}",
            code="snapshot.module.utf8_invalid",
        ) from error
    try:
        # The configured ontology IRI is the stable base when Turtle omits @base.
        # Separate Graph parses keep Turtle blank-node labels document-local.
        graph = Graph().parse(data=text, format="turtle", publicID=module.ontology_iri)
    except (BadSyntax, ParserError, ValueError) as error:
        raise SnapshotBuildError(
            f"Module '{module.module_id}' TBox is not valid Turtle: {module.tbox.path}",
            code="snapshot.module.turtle_invalid",
        ) from error

    declared = set(graph.subjects(RDF.type, OWL.Ontology))
    configured = validate_ontology_declarations(
        module.ontology_iri, module.ontology_declarations
    )
    expected = {URIRef(iri) for iri in configured or (module.ontology_iri,)}
    if (declared or configured is not None) and declared != expected:
        raise SnapshotBuildError(
            f"Module '{module.module_id}' declares ontology {sorted(map(str, declared))}; "
            f"expected {sorted(map(str, expected))}",
            code="snapshot.module.declarations_mismatch",
        )
    imports: set[str] = set()
    for subject, imported in graph.subject_objects(OWL.imports):
        if subject not in expected:
            raise SnapshotBuildError(
                f"Module '{module.module_id}' has owl:imports on {subject!s}; "
                f"expected ontology declarations {sorted(map(str, expected))}",
                code="snapshot.import.owner_mismatch",
            )
        if not isinstance(imported, URIRef):
            raise SnapshotBuildError(
                f"Module '{module.module_id}' has a non-IRI owl:imports value {imported!s}",
                code="snapshot.import.iri_required",
            )
        imports.add(str(imported))
    return graph, bool(declared), tuple(sorted(imports))


def _manifest_module(module: ModuleSource, declaration_present: bool) -> ManifestModule:
    artifacts = tuple(
        sorted(
            (
                ManifestArtifact(
                    role=artifact.role, source=_source_manifest(artifact.source)
                )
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
            module.ontology_iri,
            module.ontology_declarations,
        ),
    )


def _linked_documents(
    linked_data: LinkedDataDiscovery,
) -> tuple[
    list[ManifestLinkedDocument],
    list[tuple[ManifestLinkedDocument, Graph]],
    dict[str, list[tuple[ManifestLinkedDocument, Graph]]],
]:
    linked_graphs: list[tuple[ManifestLinkedDocument, Graph]] = []
    documents: list[ManifestLinkedDocument] = []
    by_canonical: dict[str, list[tuple[ManifestLinkedDocument, Graph]]] = {}
    for document in linked_data.documents:
        if hashlib.sha256(document.raw).hexdigest() != document.raw_sha256:
            raise SnapshotIntegrityError(
                f"Linked-data raw hash mismatch: {document.final_url}"
            )
        if (
            hashlib.sha256(document.canonical_turtle).hexdigest()
            != document.canonical_sha256
        ):
            raise SnapshotIntegrityError(
                f"Linked-data canonical hash mismatch: {document.final_url}"
            )
        try:
            graph = Graph().parse(
                data=document.canonical_turtle, format="nt", publicID=document.final_url
            )
        except (BadSyntax, ParserError, ValueError) as error:
            raise SnapshotIntegrityError(
                f"Invalid linked-data RDF: {document.final_url}"
            ) from error
        item = ManifestLinkedDocument(
            requested_url=document.requested_url,
            final_url=document.final_url,
            media_type=document.media_type,
            rdf_format=document.rdf_format,
            raw_sha256=document.raw_sha256,
            canonical_sha256=document.canonical_sha256,
            ontology_iris=tuple(sorted(document.ontology_iris)),
        )
        declared_ontologies = tuple(
            sorted(
                str(s)
                for s in graph.subjects(RDF.type, OWL.Ontology)
                if isinstance(s, URIRef)
            )
        )
        if declared_ontologies != item.ontology_iris:
            raise SnapshotIntegrityError(
                f"Linked-data ontology identity mismatch: {item.final_url}"
            )
        by_canonical.setdefault(item.canonical_sha256, []).append((item, graph))
        linked_graphs.append((item, graph))
        documents.append(item)
    return documents, linked_graphs, by_canonical


def _linked_resolutions(
    linked_data: LinkedDataDiscovery,
    import_map: Mapping[str, str] | None,
    by_canonical: dict[str, list[tuple[ManifestLinkedDocument, Graph]]],
) -> tuple[tuple[ManifestLinkedResolution, ...], dict[str, str]]:
    linked_imports: dict[str, str] = {}
    resolutions = tuple(
        sorted(
            (
                ManifestLinkedResolution(
                    iri=item.iri,
                    kind=item.kind,
                    status=item.status,
                    document_sha256=item.document_sha256,
                    target_ontology_iri=(import_map or {}).get(item.iri, item.iri)
                    if item.kind == "import"
                    else None,
                    detail=item.detail,
                )
                for item in linked_data.resolutions
            ),
            key=lambda item: (
                item.kind,
                item.iri,
                item.status,
                item.document_sha256 or "",
                item.detail,
            ),
        )
    )
    for resolution in resolutions:
        if resolution.status == "resolved":
            candidates = by_canonical.get(resolution.document_sha256 or "", ())
            if not candidates:
                raise SnapshotIntegrityError(
                    f"Linked-data resolution lacks document: {resolution.iri}"
                )
            declared_iri = (
                resolution.target_ontology_iri
                if resolution.kind == "import"
                else resolution.iri
            )
            if not any(
                declared_iri
                in (
                    document.ontology_iris
                    if resolution.kind == "import"
                    else declared_terms(graph)
                )
                for document, graph in candidates
            ):
                raise SnapshotIntegrityError(
                    f"Linked-data resolution lacks exact declaration: {resolution.iri}"
                )
        if resolution.kind == "import" and resolution.status == "resolved":
            prior = linked_imports.setdefault(
                resolution.iri, resolution.document_sha256 or ""
            )
            if prior != resolution.document_sha256:
                raise SnapshotIntegrityError(
                    f"Conflicting linked-data import: {resolution.iri}"
                )
    return resolutions, linked_imports


def _module_index(
    modules: tuple[ModuleSource, ...],
) -> tuple[
    dict[str, ModuleSource],
    dict[str, ModuleSource],
]:
    by_id: dict[str, ModuleSource] = {}
    by_iri: dict[str, ModuleSource] = {}
    declaration_owners: dict[str, str] = {}
    for module in modules:
        if module.module_id in by_id:
            raise SnapshotBuildError(
                f"Duplicate module ID '{module.module_id}'",
                code="snapshot.module.id_duplicate",
            )
        if module.ontology_iri in by_iri:
            raise SnapshotBuildError(
                f"Duplicate ontology IRI '{module.ontology_iri}'",
                code="snapshot.module.ontology_iri_duplicate",
            )
        declarations = validate_ontology_declarations(
            module.ontology_iri,
            module.ontology_declarations,
        ) or (module.ontology_iri,)
        for declaration in declarations:
            prior = declaration_owners.setdefault(declaration, module.module_id)
            if prior != module.module_id:
                raise SnapshotBuildError(
                    f"Ontology declaration '{declaration}' belongs to both '{prior}' "
                    f"and '{module.module_id}'",
                    code="snapshot.module.declaration_owner_conflict",
                )
        by_id[module.module_id] = module
        by_iri[module.ontology_iri] = module
    _check_sources(modules)

    return by_id, by_iri


def _import_aliases(
    import_map: Mapping[str, str] | None, by_iri: Mapping[str, ModuleSource]
) -> dict[str, str]:
    aliases: dict[str, str] = {}
    if import_map is not None:
        if not isinstance(import_map, Mapping):
            raise ValueError("import_map must map exact IRI strings to canonical IRIs")
        for requested, target_iri in import_map.items():
            if not isinstance(requested, str) or not isinstance(target_iri, str):
                raise ValueError("import_map keys and values must be IRI strings")
            try:
                validated_ontology_iri(requested)
                validated_ontology_iri(target_iri)
            except ValueError as error:
                raise ValueError(f"Invalid import_map IRI: {error}") from error
            if requested in by_iri and requested != target_iri:
                raise SnapshotBuildError(
                    f"Ambiguous import mapping for canonical IRI '{requested}'",
                    code="snapshot.import.mapping_ambiguous",
                )
            aliases[requested] = target_iri

    return aliases


def _linked_git_edges(
    linked_graphs: list[tuple[ManifestLinkedDocument, Graph]],
    by_iri: Mapping[str, ModuleSource],
    aliases: Mapping[str, str],
    linked_imports: Mapping[str, str],
    combined: Graph,
) -> list[ManifestLinkedGitEdge]:
    git_import_edges: list[ManifestLinkedGitEdge] = []
    for linked_document, graph in linked_graphs:
        for imported_node in graph.objects(None, OWL.imports):
            if not isinstance(imported_node, URIRef):
                raise SnapshotBuildError(
                    "Linked-data document has non-IRI owl:imports",
                    code="snapshot.import.iri_required",
                )
            imported_iri = str(imported_node)
            target = by_iri.get(aliases.get(imported_iri, imported_iri))
            if target is not None:
                git_import_edges.append(
                    ManifestLinkedGitEdge(
                        source_final_url=linked_document.final_url,
                        imported_iri=imported_iri,
                        target_module_id=target.module_id,
                        target_ontology_iri=target.ontology_iri,
                    )
                )
            elif imported_iri not in linked_imports:
                raise SnapshotBuildError(
                    f"Linked-data import unresolved: {imported_iri}",
                    code="snapshot.import.unresolved",
                )
        combined += graph

    return git_import_edges


def build_snapshot(
    *,
    root_module_ids: tuple[str, ...],
    modules: tuple[ModuleSource, ...],
    import_map: Mapping[str, str] | None = None,
    linked_data: LinkedDataDiscovery | None = None,
    linked_data_policy: LinkedDataPolicy | None = None,
    linked_data_canonicalizer: str | None = None,
    linked_data_discovery_version: str | None = None,
) -> SnapshotBuild:
    """Resolve pinned Git and optional read-only RDF dependencies.

    No source is fetched and RDFLib's Turtle parser does not dereference owl:imports.
    """
    if not isinstance(root_module_ids, tuple) or not root_module_ids:
        raise ValueError("root_module_ids must be a nonempty tuple")
    if not isinstance(modules, tuple) or any(
        not isinstance(module, ModuleSource) for module in modules
    ):
        raise ValueError("modules must be a tuple of ModuleSource")
    if any(not isinstance(root, str) for root in root_module_ids):
        raise ValueError("root_module_ids must contain strings")
    if len(root_module_ids) != len(set(root_module_ids)):
        raise SnapshotBuildError(
            "root_module_ids contains duplicates", code="snapshot.root.duplicate"
        )

    linked_manifest: ManifestLinkedData | None = None
    linked_graphs: list[tuple[ManifestLinkedDocument, Graph]] = []
    linked_imports: dict[str, str] = {}
    if linked_data is not None:
        documents, linked_graphs, by_canonical = _linked_documents(linked_data)
        resolutions, linked_imports = _linked_resolutions(
            linked_data, import_map, by_canonical
        )
        linked_manifest = ManifestLinkedData(
            policy=(
                linked_data_policy or LinkedDataPolicy(enabled=True)
            ).recorded_policy(),
            discovery_version=linked_data_discovery_version or DISCOVERY_VERSION,
            canonicalizer=linked_data_canonicalizer
            or f"rdflib/{rdflib.__version__}:canonical-nt-v1",
            documents=tuple(
                sorted(
                    documents,
                    key=lambda item: (
                        item.final_url,
                        item.requested_url,
                        item.raw_sha256,
                    ),
                )
            ),
            resolutions=resolutions,
        )

    by_id, by_iri = _module_index(modules)
    aliases = _import_aliases(import_map, by_iri)

    for root_id in root_module_ids:
        if root_id not in by_id:
            raise SnapshotBuildError(
                f"Unknown root module '{root_id}'", code="snapshot.root.unknown"
            )

    combined = Graph()
    manifest_modules: list[ManifestModule] = []
    edges: list[ImportEdge] = []
    external_imports = {
        str(imported)
        for _, graph in linked_graphs
        for imported in graph.objects(None, OWL.imports)
        if isinstance(imported, URIRef)
    }
    for module, graph, declared, imports in reachable_git_modules(
        root_module_ids,
        modules,
        aliases,
        external_imports,
    ):
        module_id = module.module_id
        combined += graph
        manifest_modules.append(_manifest_module(module, declared))
        for imported in imports:
            canonical = aliases.get(imported, imported)
            target = by_iri.get(canonical)
            if target is None and imported in linked_imports:
                continue
            if target is None:
                raise SnapshotBuildError(
                    f"Module '{module_id}' import '{imported}' has no configured "
                    f"canonical module for '{canonical}'",
                    code="snapshot.import.unresolved",
                )
            edges.append(
                ImportEdge(
                    module_id=module_id,
                    imported_iri=imported,
                    target_module_id=target.module_id,
                    target_ontology_iri=target.ontology_iri,
                )
            )

    git_import_edges = _linked_git_edges(
        linked_graphs, by_iri, aliases, linked_imports, combined
    )

    if linked_manifest is not None:
        linked_manifest = linked_manifest.model_copy(
            update={
                "git_import_edges": tuple(
                    sorted(
                        git_import_edges,
                        key=lambda edge: (
                            edge.source_final_url,
                            edge.imported_iri,
                            edge.target_module_id,
                        ),
                    )
                ),
            }
        )

    manifest = SnapshotManifest(
        schema_version=2,
        root_module_ids=tuple(sorted(root_module_ids)),
        modules=tuple(sorted(manifest_modules, key=lambda item: item.module_id)),
        import_edges=tuple(
            sorted(
                edges,
                key=lambda edge: (
                    edge.module_id,
                    edge.imported_iri,
                    edge.target_module_id,
                ),
            )
        ),
        linked_data=linked_manifest,
    )
    return SnapshotBuild(manifest=manifest, graph=combined)
