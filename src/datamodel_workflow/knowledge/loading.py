"""Bind one verified WP4 manifest to the pure per-source knowledge index."""

from __future__ import annotations

import hashlib

from gta.completion import Message, estimate_tokens
from rdflib import Graph

from ..datamodel_snapshots.builder import SnapshotBuild
from ..datamodel_snapshots.resolver import SnapshotResolver
from .config import KnowledgeConfig
from .index import build_index
from .ranking import KnowledgeContext, select_context


def full_context_from_snapshot(
    resolver: SnapshotResolver,
    build: SnapshotBuild,
    config: KnowledgeConfig,
    *,
    token_budget: int,
) -> KnowledgeContext:
    """Render every owned term or fail before generation; no unapproved cutoff."""
    modules = {module.module_id: module for module in build.manifest.modules}
    owners = {module.module_id: module for module in config.modules}
    if not set(owners) <= set(modules):
        raise ValueError("knowledge ownership references a missing snapshot module")
    source_graphs: dict[str, Graph] = {}
    for module in build.manifest.modules:
        source = module.tbox
        owner = owners.get(module.module_id)
        if owner is not None and (owner.ontology_iri, owner.repository, owner.path) != (
            module.ontology_iri,
            source.repository,
            source.path,
        ):
            raise ValueError(
                f"knowledge source differs from pinned module {owner.module_id}"
            )
        pinned = resolver.source.read_pinned_file(
            source.repository,
            source.commit_sha,
            source.path,
        )
        if (
            pinned.expected_blob_sha != source.blob_sha
            or hashlib.sha256(pinned.content).hexdigest() != source.sha256
        ):
            raise ValueError(f"knowledge source content differs for {module.module_id}")
        source_graphs[module.module_id] = Graph().parse(
            data=pinned.content.decode("utf-8"),
            format="turtle",
            publicID=module.ontology_iri,
        )
    index = build_index(
        source_graphs,
        config=config,
        closure_sha256=build.closure_sha256,
    )
    # GTA exposes an estimate, not a model-specific token guarantee. This
    # budget applies to context alone; the full request is checked separately.
    context = select_context(
        index,
        "",
        mode="full",
        token_budget=token_budget,
        token_counter=lambda text: (
            estimate_tokens((Message(role="user", content=text),)).tokens
        ),
    )
    if context.truncated:
        raise ValueError("full knowledge context exceeds the estimated token budget")
    if not context.terms:
        raise ValueError("configured knowledge ownership yielded no model terms")
    return context
