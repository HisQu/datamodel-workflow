"""Read-only viewer projection of the project's verified snapshot closure."""

from __future__ import annotations

from typing import Any

from rdflib import Graph
from rdflib.exceptions import ParserError
from rdflib.plugins.parsers.notation3 import BadSyntax

from datamodel_workflow.core.errors import IntegrityViolation, ResourceNotFound

from ..datamodel_snapshots.config import SnapshotCatalog
from ..datamodel_snapshots.models import ManifestModule, SnapshotManifest
from ..datamodel_snapshots.resolver import SnapshotResolver
from ..knowledge.config import KnowledgeConfig
from .ontology_viewer import build_ontology_viewer_model_from_graph


class CorePreviewError(IntegrityViolation):
    """Frozen module data cannot satisfy the requested read-only projection."""


class CorePreviewNotFound(ResourceNotFound):
    """The requested closure or module is outside the configured catalog."""


_INSPECTION_WARNING = (
    "Read-only snapshot inspection; this view does not approve SHACL, "
    "competency questions, examples or a release."
)


def _warnings(
    manifest: SnapshotManifest, *, freshness: str, moved_tag: bool
) -> list[str]:
    warnings = [_INSPECTION_WARNING]
    if freshness == "stale":
        warnings.append("GitHub was unavailable; this is a stale immutable read.")
    elif freshness == "historical":
        warnings.append("This pinned closure does not verify the current Git ref.")
    if moved_tag:
        warnings.append(
            "A configured release tag moved from its first observed commit."
        )
    if manifest.linked_data is not None:
        unresolved = sum(
            item.status != "resolved" for item in manifest.linked_data.resolutions
        )
        if unresolved:
            warnings.append(
                f"{unresolved} external references remain unresolved; "
                "see snapshot resolution details."
            )
    return warnings


def _source_role(module: ManifestModule, knowledge: KnowledgeConfig | None) -> str:
    if knowledge is None:
        return "unclassified"
    owner = next(
        (item for item in knowledge.modules if item.module_id == module.module_id), None
    )
    if owner is None:
        return "imported"
    if (owner.ontology_iri, owner.repository, owner.path) != (
        module.ontology_iri,
        module.tbox.repository,
        module.tbox.path,
    ):
        raise CorePreviewError(
            f"configured ownership differs from snapshot: {module.module_id}"
        )
    return "owned"


def _model(
    graph: Graph, raw_ttl: str, version: str, warnings: list[str]
) -> dict[str, Any]:
    model = build_ontology_viewer_model_from_graph(
        graph=graph,
        ttl_content=raw_ttl,
        branch="snapshot",
        version=version,
    )
    model["source"]["warnings"].extend(warnings)
    return model


def read_core_preview(
    *,
    catalog: SnapshotCatalog,
    knowledge: KnowledgeConfig | None,
    resolver: SnapshotResolver,
    module_id: str = "combined",
    closure_sha256: str | None = None,
) -> dict[str, Any]:
    """Return one selected view; module switches read the same cached closure."""
    freshness: str
    if closure_sha256 is None:
        result = resolver.resolve(
            root_module_ids=catalog.root_module_ids,
            modules=catalog.modules,
            import_map=catalog.import_map,
            linked_data_policy=catalog.linked_data,
        )
        build = result.build
        manifest = build.manifest
        freshness = result.freshness
        moved_tag = any(ref.ref_moved for ref in result.refs)
    else:
        cached_manifest = resolver.cache.get_manifest(closure_sha256)
        if cached_manifest is None or not catalog.allows_manifest(cached_manifest):
            raise CorePreviewNotFound("Snapshot not found for project.")
        manifest = cached_manifest
        build = None
        freshness = "historical"
        moved_tag = False
    if module_id != "combined" and module_id not in {
        module.module_id for module in manifest.modules
    }:
        raise CorePreviewNotFound(f"Module {module_id} is not in this closure.")

    warnings = _warnings(manifest, freshness=freshness, moved_tag=moved_tag)
    modules = [
        {
            "id": module.module_id,
            "ontology_iri": module.ontology_iri,
            "repository": module.tbox.repository,
            "path": module.tbox.path,
            "commit_sha": module.tbox.commit_sha,
            "ttl_sha256": module.tbox.sha256,
            "source_role": _source_role(module, knowledge),
            "read_only": True,
        }
        for module in manifest.modules
    ]
    if module_id == "combined":
        if build is None:
            build = resolver.load(closure_sha256 or manifest.closure_sha256)
            if build is None:
                raise CorePreviewNotFound("Snapshot not found for project.")
        graph = build.graph
        raw_ttl = graph.serialize(format="turtle")
        version = manifest.closure_sha256
    else:
        module = next(item for item in manifest.modules if item.module_id == module_id)
        content = resolver.read_manifest_source(module.tbox)
        try:
            raw_ttl = content.decode("utf-8")
            graph = Graph().parse(
                data=raw_ttl, format="turtle", publicID=module.ontology_iri
            )
        except (UnicodeError, BadSyntax, ParserError, ValueError) as exc:
            raise CorePreviewError(f"Invalid pinned Turtle for {module_id}.") from exc
        version = module.tbox.commit_sha
    return {
        "success": True,
        "enabled": True,
        "closure_sha256": manifest.closure_sha256,
        "freshness": freshness,
        "modules": modules,
        "selected": {
            "module_id": module_id,
            "model": _model(graph, raw_ttl, version, warnings),
            "raw_ttl": raw_ttl,
        },
    }
