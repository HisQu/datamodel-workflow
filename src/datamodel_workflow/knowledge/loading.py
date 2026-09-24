"""Bind one verified WP4 manifest to the pure per-source knowledge index."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from gta.completion import Message, estimate_tokens
from rdflib import Graph

from ..datamodel_snapshots.builder import SnapshotBuild
from ..datamodel_snapshots.models import SnapshotManifest
from ..datamodel_snapshots.resolver import SnapshotResolver
from ..validation.identity import verify_file
from ..validation.models import RdfInput
from .config import KnowledgeConfig
from .index import KnowledgeIndex, build_index
from .ranking import KnowledgeContext, select_context


@dataclass(frozen=True)
class LoadedKnowledge:
    index: KnowledgeIndex
    context: KnowledgeContext


def knowledge_from_snapshot(
    resolver: SnapshotResolver,
    build: SnapshotBuild,
    config: KnowledgeConfig,
    *,
    token_budget: int,
) -> LoadedKnowledge:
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
    return _from_graphs(source_graphs, config, build.closure_sha256, token_budget)


def knowledge_from_frozen_inputs(
    manifest: SnapshotManifest,
    modules: tuple[RdfInput, ...],
    config: KnowledgeConfig,
    *,
    token_budget: int,
) -> LoadedKnowledge:
    """Rebuild request tools from persisted exact bytes without network access."""
    by_path = {item.path: item for item in modules}
    if len(by_path) != len(modules):
        raise ValueError("duplicate frozen ontology path")
    owners = {item.module_id: item for item in config.modules}
    if not set(owners) <= {item.module_id for item in manifest.modules}:
        raise ValueError("knowledge ownership references a missing snapshot module")
    graphs: dict[str, Graph] = {}
    for module in manifest.modules:
        source = by_path.get(module.tbox.path)
        owner = owners.get(module.module_id)
        if source is None or source.sha256 != module.tbox.sha256:
            raise ValueError("frozen ontology differs from pinned manifest")
        if owner is not None and (owner.ontology_iri, owner.repository, owner.path) != (
            module.ontology_iri, module.tbox.repository, module.tbox.path
        ):
            raise ValueError(f"knowledge source differs from pinned module {owner.module_id}")
        verify_file(source)
        graphs[module.module_id] = Graph().parse(
            data=source.content.decode("utf-8"), format="turtle",
            publicID=module.ontology_iri,
        )
    if len(graphs) != len(modules):
        raise ValueError("frozen ontology module set differs from pinned manifest")
    return _from_graphs(graphs, config, manifest.closure_sha256, token_budget)


def _from_graphs(
    source_graphs: dict[str, Graph],
    config: KnowledgeConfig,
    closure_sha256: str,
    token_budget: int,
) -> LoadedKnowledge:
    index = build_index(
        source_graphs,
        config=config,
        closure_sha256=closure_sha256,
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
    return LoadedKnowledge(index=index, context=context)


def full_context_from_snapshot(
    resolver: SnapshotResolver,
    build: SnapshotBuild,
    config: KnowledgeConfig,
    *,
    token_budget: int,
) -> KnowledgeContext:
    """Retain the annotation API while sharing its verified index with tools."""
    return knowledge_from_snapshot(
        resolver, build, config, token_budget=token_budget
    ).context
