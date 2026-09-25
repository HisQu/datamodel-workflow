"""Build source-aware knowledge context from a verified ontology snapshot."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from gta.completion import Message, estimate_tokens
from rdflib import Graph

from ..datamodel_snapshots.builder import SnapshotBuild
from ..datamodel_snapshots.models import SnapshotManifest
from ..rdf import verify_file
from ..validation.models import RdfInput
from .config import KnowledgeConfig
from .index import KnowledgeIndex, build_index
from .ranking import ContextMode, KnowledgeContext, select_context

if TYPE_CHECKING:
    from ..datamodel_snapshots.resolver import SnapshotResolver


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
    mode: ContextMode = "full",
    query_text: str = "",
) -> LoadedKnowledge:
    """Render every owned term or fail before generation; no unapproved cutoff."""
    sources = tuple(
        RdfInput(module.tbox.path, resolver.read_manifest_source(module.tbox), module.tbox.sha256)
        for module in build.manifest.modules
    ) + tuple(RdfInput(*item) for item in resolver.dependency_inputs(build.manifest))
    return knowledge_from_frozen_inputs(
        build.manifest, sources, config, token_budget=token_budget,
        mode=mode, query_text=query_text,
    )


def knowledge_from_frozen_inputs(
    manifest: SnapshotManifest,
    modules: tuple[RdfInput, ...],
    config: KnowledgeConfig,
    *,
    token_budget: int,
    mode: ContextMode = "full",
    query_text: str = "",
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
    if manifest.linked_data is not None:
        for document in manifest.linked_data.documents:
            source = by_path.get(document.final_url)
            if source is None or source.sha256 != document.canonical_sha256:
                raise ValueError("frozen linked ontology differs from pinned manifest")
            verify_file(source)
            # This key cannot collide with a configured, editable module ID.
            graphs[document.final_url] = Graph().parse(data=source.content, format="turtle")
    if len(graphs) != len(modules):
        raise ValueError("frozen ontology module set differs from pinned manifest")
    return _from_graphs(
        graphs, config, manifest.closure_sha256, token_budget,
        mode=mode, query_text=query_text,
    )


def _from_graphs(
    source_graphs: dict[str, Graph],
    config: KnowledgeConfig,
    closure_sha256: str,
    token_budget: int,
    *,
    mode: ContextMode = "full",
    query_text: str = "",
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
        query_text,
        mode=mode,
        token_budget=token_budget,
        token_counter=lambda text: (
            estimate_tokens((Message(role="user", content=text),)).tokens
        ),
    )
    if context.truncated and mode == "full":
        raise ValueError("full knowledge context exceeds the estimated token budget")
    if not context.terms:
        raise ValueError("selected knowledge context yielded no model terms")
    return LoadedKnowledge(index=index, context=context)


def full_context_from_snapshot(
    resolver: SnapshotResolver,
    build: SnapshotBuild,
    config: KnowledgeConfig,
    *,
    token_budget: int,
    mode: ContextMode = "full",
    query_text: str = "",
) -> KnowledgeContext:
    """Retain the annotation API while sharing its verified index with tools."""
    return knowledge_from_snapshot(
        resolver, build, config, token_budget=token_budget,
        mode=mode, query_text=query_text,
    ).context
