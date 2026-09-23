"""Read-only presentation of explicitly selected modules, without import resolution."""

from __future__ import annotations

import json
from typing import Any

from rdflib import Graph
from requests import RequestException

from ..application_settings import ApplicationSettings
from ..content_hash import utf8_sha256
from ..projects.config import CorePreviewConfig, CorePreviewModule
from ..projects.context import DatamodelSelector, RunContext
from .ontology_files import (
    ProjectAccessError,
    SourceFileReader,
    require_ontology_read_access,
)
from .ontology_viewer import build_ontology_viewer_model_from_graph


PREVIEW_WARNINGS = (
    "Read-only preview of the configured source modules. External imports are not resolved.",
    "This preview has no SHACL, competency-question or reasoning approval; "
    "its manifest hash is not an import-closure identity.",
    "The combined Turtle view is generated for inspection; individual modules retain "
    "their exact source text. This preview does not change generation or publishing.",
)


class CorePreviewError(ValueError):
    """A configured module cannot be presented; partial previews are rejected."""


def _read_module(
    config: CorePreviewConfig, module: CorePreviewModule, fetch_file: SourceFileReader
) -> tuple[str, Graph]:
    label = f"Core preview module '{module.id}' ({module.path})"
    try:
        content, _, _ = fetch_file(
            config.repository, module.path,
            ref_type="commit", ref_name=config.commit_sha,
        )
    except (RequestException, UnicodeError, KeyError, RuntimeError) as error:
        raise CorePreviewError(f"{label} could not be read.") from error
    try:
        # A separate parser instance scopes prefix and blank-node labels to each
        # document. Turtle parsing does not dereference owl:imports.
        graph = Graph().parse(data=content, format="turtle")
    except Exception as error:
        raise CorePreviewError(f"{label} is not valid Turtle.") from error
    if not graph:
        raise CorePreviewError(f"{label} contains no RDF statements.")
    return content, graph


def _viewer_model(graph: Graph, content: str, commit_sha: str) -> dict[str, Any]:
    model = build_ontology_viewer_model_from_graph(
        graph=graph, ttl_content=content, branch="core-preview", version=commit_sha,
    )
    model["source"]["warnings"].extend(PREVIEW_WARNINGS)
    return model


def read_core_preview(
    *, settings: ApplicationSettings, context: RunContext, fetch_file: SourceFileReader
) -> dict[str, Any]:
    """Load the whole explicit manifest using one injected immutable configuration."""
    require_ontology_read_access(settings=settings, context=context)
    config = settings.project.core_preview
    if config is None:
        return {"success": True, "enabled": False}
    if (
        not isinstance(context.datamodel, DatamodelSelector)
        or context.datamodel.ref_type != "commit"
        or context.datamodel.ref_name != config.commit_sha
    ):
        raise ProjectAccessError("Core preview only serves its configured commit.")

    combined = Graph()
    modules: list[dict[str, Any]] = []
    for module in config.modules:
        content, graph = _read_module(config, module, fetch_file)
        combined += graph
        modules.append({
            "id": module.id,
            "path": module.path,
            "ttl_sha256": utf8_sha256(content),
            "raw_ttl": content,
            "model": _viewer_model(graph, content, config.commit_sha),
        })

    repository = f"HisQu/{config.repository}"
    manifest = {
        "repository": repository,
        "commit_sha": config.commit_sha,
        "modules": sorted(
            ({key: module[key] for key in ("id", "path", "ttl_sha256")}
             for module in modules),
            key=lambda module: module["id"],
        ),
    }
    combined_ttl = combined.serialize(format="turtle")
    return {
        "success": True,
        "enabled": True,
        "repository": repository,
        "commit_sha": config.commit_sha,
        "manifest_sha256": utf8_sha256(json.dumps(
            manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )),
        "modules": modules,
        "model": _viewer_model(combined, combined_ttl, config.commit_sha),
        "raw_ttl": combined_ttl,
        "warnings": list(PREVIEW_WARNINGS),
    }
