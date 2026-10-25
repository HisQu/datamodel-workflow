"""The model and source graphs of a release (K-10): what module B holds that a viewer needs
beside the extracted data. Module D reads them through a port that module B's adapter
fills, so D imports nothing of B (architecture §4.3).

A release names the exact versions it was built from (`ReleaseContext`), so its graphs
rebuild byte for byte; without a port (a test, an installation without project content)
a release has none, as before M3-5.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, final

from dmw.data.knowledge.domain.datasets import ReleaseContext
from dmw.data.knowledge.graphs.release_graphs import (
    ModelModule,
    SourceDocument,
    release_context_quads,
)
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.kernel.rdf import Iri, Quad


class ReleaseSources(Protocol):
    """Module B's immutable versions, as D's own values."""

    async def model_modules(
        self,
        content_version: CollectionVersionRef,
        *,
        blank_node: Callable[[VersionRef, str], Iri],
    ) -> Sequence[ModelModule]:
        """The ontology modules of a project content version. `blank_node` names the IRI
        a module's blank node (by its canonical label) becomes."""
        ...

    async def source_document(self, reference: VersionRef) -> SourceDocument:
        """One document version with its text and segments."""
        ...


@final
class LateReleaseSources:
    """The port, attached once module B exists: D is built first, because B's check
    engine is D's. Detached, a release carries no model and source graphs."""

    __slots__ = ("_sources",)

    def __init__(self) -> None:
        self._sources: ReleaseSources | None = None

    def attach(self, sources: ReleaseSources) -> None:
        self._sources = sources

    @property
    def attached(self) -> ReleaseSources | None:
        return self._sources


def context_of(facts: Sequence[ExtractionFacts]) -> ReleaseContext:
    """Which model versions and documents the members rest on. The graph names are filled
    in when the graphs are built."""
    models = {
        version for version in (_model_version(item) for item in facts) if version is not None
    }
    documents = {document for item in facts for document in item.documents or (item.document,)}
    return ReleaseContext(
        model_versions=tuple(sorted(models)), documents=tuple(sorted(documents)), graphs=()
    )


async def build_context(
    sources: ReleaseSources, context: ReleaseContext, iris: KnowledgeIris
) -> tuple[list[Quad], ReleaseContext]:
    """The quads of the release's model and source graphs, and the context with their
    names, sorted."""
    modules: dict[VersionRef, ModelModule] = {}
    for text in context.model_versions:
        for module in await sources.model_modules(
            CollectionVersionRef.parse(text), blank_node=iris.blank_node
        ):
            modules.setdefault(module.reference, module)
    documents: list[SourceDocument] = [
        await sources.source_document(VersionRef.parse(text)) for text in context.documents
    ]
    ordered = [modules[reference] for reference in sorted(modules, key=str)]
    quads = release_context_quads(ordered, documents, iris)
    names = sorted(
        {iris.item_version(module.reference).value for module in ordered}
        | {iris.item_version(document.reference).value for document in documents}
    )
    return quads, context.model_copy(update={"graphs": tuple(names)})


def _model_version(facts: ExtractionFacts) -> str | None:
    if facts.instance_data is not None:
        return facts.instance_data.model
    generation = facts.generation
    return generation.content_version if generation.kind == "agent_turn" else None
