"""Read-only viewer projection of the project's verified snapshot closure."""

from __future__ import annotations

from typing import Any

from rdflib import Graph
from rdflib.exceptions import ParserError
from rdflib.plugins.parsers.notation3 import BadSyntax

from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel.snapshots.resolver import SnapshotResolver
from ..knowledge.config import KnowledgeConfig
from ..knowledge.selection import select_snapshot_source_role
from datamodel_workflow.datamodel.views.rdf import (
    CorePreviewError,
    CorePreviewNotFound,
    build_snapshot_warnings,
    build_snapshot_viewer_model,
)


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

    warnings = build_snapshot_warnings(
        manifest, freshness=freshness, moved_tag=moved_tag
    )
    modules = [
        {
            "id": module.module_id,
            "ontology_iri": module.ontology_iri,
            "repository": module.tbox.repository,
            "path": module.tbox.path,
            "commit_sha": module.tbox.commit_sha,
            "ttl_sha256": module.tbox.sha256,
            "source_role": select_snapshot_source_role(module, knowledge),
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
            "model": build_snapshot_viewer_model(graph, raw_ttl, version, warnings),
            "raw_ttl": raw_ttl,
        },
    }
