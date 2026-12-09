"""What module B provides for a release: the model and source graphs a viewer needs beside
the extracted data (K-10), and the checks that run on the release (D4) and before a result is
accepted (E3). Module D reads them through a port that module B's adapter fills, so D imports
nothing of B (architecture §4.3).

A release names the exact versions it was built from (`ReleaseContext`), so its graphs
rebuild byte for byte; without a port (a test, an installation without project content)
a release has none, as before M3-5, and no check report, so it cannot be exported.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, final

from dmw.data.knowledge.domain.datasets import ReleaseContext
from dmw.data.knowledge.graphs.release_graphs import (
    ModelModule,
    SourceDocument,
    release_context_quads,
)
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.domain.release_checks import MemberProblem
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.kernel.checks import (
        CheckReport,
        CheckStatus,
        ClaimKind,
        DerivedGraph,
        ReasoningProfile,
    )
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.rdf import Iri, Quad


@dataclass(frozen=True, slots=True)
class InstanceDataCheck:
    """Module B's check of instance data, as D's values."""

    status: CheckStatus
    """Whether the data may be accepted: `PASSED` only when the reasoning ran and found
    nothing, and nothing else blocks (`acceptance_gate`)."""
    problems: tuple[MemberProblem, ...]
    """What keeps it from passing."""
    report: CheckReport | None
    """The engine's report; `None` when the terms gate stopped it before the engine ran."""


class ReleaseSources(Protocol):
    """Module B's immutable versions and its checkers, as D's own values."""

    async def latest_content_version(self, project_id: ProjectId) -> CollectionVersionRef:
        """The project's newest merged model version: what a new release is checked
        against unless another is chosen."""
        ...

    async def merged_content_version(
        self, project_id: ProjectId, commit: GitObjectId
    ) -> CollectionVersionRef:
        """A chosen model version (K-12): `commit` on the project content's `main`;
        `resource_not_found` otherwise."""
        ...

    async def check_terms(
        self, content_version: CollectionVersionRef, statements: Sequence[str]
    ) -> tuple[MemberProblem, ...]:
        """The terms gate a submission of instance data passes (K-9), at `content_version`,
        on these statements' `urn:dmw:entity:` triples."""
        ...

    async def check_published(
        self, content_version: CollectionVersionRef, graph: bytes
    ) -> CheckReport:
        """The version's shapes and consistency checks, in one run, on the model plus this
        N-Triples graph: a release's members merged with their stable IRIs."""
        ...

    async def derived(self, content_version: CollectionVersionRef, graph: bytes) -> DerivedGraph:
        """What follows from this N-Triples graph under the version's model and derivation
        rules (checks.md DR-2), rebuilt on every call."""
        ...

    async def check_instance_data(
        self,
        content_version: CollectionVersionRef,
        statements: Sequence[str],
        *,
        claims: Sequence[ClaimKind],
        reasoning_profile: ReasoningProfile | None,
    ) -> InstanceDataCheck:
        """The check a submission of instance data passes (K-9, E3), at `content_version`,
        on these statements' `urn:dmw:entity:` triples together: the terms gate, then the
        reasoning in `reasoning_profile` (the engine's own when `None`, R8) and the shapes,
        in the engine's order; with one claim per statement, so an interpretive one is a
        problem (R6). A problem for each thing that keeps it from passing."""
        ...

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


def context_of(facts: Sequence[ExtractionFacts], content_version: str) -> ReleaseContext:
    """The model version the members were checked against, and the documents they rest on.
    The graph names are filled in when the graphs are built."""
    documents = {document for item in facts for document in item.documents or (item.document,)}
    return ReleaseContext(
        model_versions=(content_version,), documents=tuple(sorted(documents)), graphs=()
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


def written_against(facts: ExtractionFacts) -> str | None:
    """The model version a result was made against: the instance data's model, or for
    annotations the turn's content version."""
    if facts.instance_data is not None:
        return facts.instance_data.model
    generation = facts.generation
    return generation.content_version if generation.kind == "agent_turn" else None
