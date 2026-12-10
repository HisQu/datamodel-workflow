"""The process graph of a content version (process-governance.md PG-2): read the process
items at a commit, describe each one (cached per blob) and the whole (cached per content
version); and one Workflow version packaged with it as a draft Workflow RO-Crate (GW-11).
Derived data: nothing is written.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.graph.item_classes import PROCESS_ITEM_KINDS
from dmw.content.process.graph.item_triples import item_version_quads
from dmw.content.process.graph.process_graph import (
    GraphUse,
    LibraryGraphInput,
    ProcessGraphInput,
    for_use,
    process_graph,
    unheld_pins,
)
from dmw.content.process.graph.resource_triples import (
    RESOURCE_KINDS,
    DescribedResource,
    described_resource,
)
from dmw.content.project.check_requests import PROCESS_GRAPH_SOURCE
from dmw.content.project.project_repository import list_item_files
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure, version_types
from dmw.content.services.process.project_libraries import library_closure
from dmw.content.services.process.run_versions import definition_reader
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.services.process.workflow_crates import workflow_crate_at
from dmw.content.versioning.blob_reads import required_blob
from dmw.kernel.checks import RdfGraphSource
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import CommitSummary, VersionStore
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.rdf import Quad
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId

    type ModuleCurators = Mapping[ProjectId, Mapping[ProjectItemKind, frozenset[UserId]]]
    """Each module's curators by item kind: the project's and its libraries'."""


@final
class ProcessGraphService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def process_graph(self, reference: CollectionVersionRef) -> bytes:
        """The graph of a project content version as canonical N-Triples; the caller has
        checked `read_project`. `RESOURCE_NOT_FOUND` for an unknown collection or commit."""
        project_id, curators, _summary = await self._content_version(reference)
        return await in_worker_thread(
            lambda: process_graph_at(
                self._context, reference, project_id, curators, use=GraphUse.READERS
            )
        )

    async def inferred_triples(self, reference: CollectionVersionRef) -> bytes:
        """What the OWL 2 RL closure adds about the graph of a project content version, as
        sorted canonical N-Triples: the version's process ontology closure (its core and
        process extensions, as the process checks reason on it) applied to the graph, by the
        check engine's derivation (checks.md DR-2), with nothing about the ontology's own
        terms. Rebuilt on every call, never stored. `CONTENT_LIMIT_EXCEEDED` if the closure
        cannot be built within the engine's limits."""
        project_id, curators, _summary = await self._content_version(reference)
        context = self._context

        def sources() -> tuple[tuple[RdfGraphSource, ...], bytes]:
            graph = process_graph_at(context, reference, project_id, curators, use=GraphUse.READERS)
            return model_closure(context, reference).process_sources(), graph

        model, graph = await in_worker_thread(sources)
        derived = await context.check_engine.derive(
            model, (RdfGraphSource(name=PROCESS_GRAPH_SOURCE, turtle=graph),), ()
        )
        if derived.problem is not None:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                f"The process graph's OWL 2 RL closure could not be built: {derived.problem}",
                details={"version": str(reference)},
            )
        return derived.n_triples

    async def workflow_crate(self, reference: CollectionVersionRef, workflow: VersionRef) -> bytes:
        """One Workflow version at a content version as a draft Workflow RO-Crate zip, with
        this graph (GW-11); the caller has checked that the project may read and name it.
        `RESOURCE_NOT_FOUND` for an unknown commit or a reference that is no Workflow."""
        project_id, curators, summary = await self._content_version(reference)
        context = self._context
        return await in_worker_thread(
            lambda: workflow_crate_at(
                context,
                reference,
                workflow,
                summary.committed_at,
                lambda draft: process_graph_at(
                    context, reference, project_id, curators, use=GraphUse.READERS, draft=draft
                ),
            )
        )

    async def _content_version(
        self, reference: CollectionVersionRef
    ) -> tuple[ProjectId, ModuleCurators, CommitSummary]:
        """The project and module curators of a content version that exists, and its commit."""
        record = await self._context.collection(
            reference.collection_id, CollectionKind.PROJECT_CONTENT
        )
        store = self._context.open_store(reference.collection_id)
        summary = await in_worker_thread(lambda: store.commit_summary(reference.commit))
        if summary is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project content has no version with this commit.",
                details={"resource_kind": "collection_version", "version": str(reference)},
            )
        curators = await module_curators(self._context, reference, record.project_id)
        return record.project_id, curators, summary


async def module_curators(
    context: ContentContext, reference: CollectionVersionRef, project_id: ProjectId
) -> ModuleCurators:
    """The curators of the project and of every library version it depends on."""
    curators = context.project_curators
    libraries = await in_worker_thread(lambda: library_closure(context, reference))
    return {
        project_id: await curators.curators_by_kind(project_id),
        **{
            library.project_id: await curators.curators_by_kind(library.project_id)
            for library in libraries
        },
    }


def process_graph_at(  # noqa: PLR0913 - who reads it and a draft are both the caller's choice
    context: ContentContext,
    reference: CollectionVersionRef,
    project_id: ProjectId,
    curators: ModuleCurators,
    *,
    use: GraphUse,
    draft: ProcessItemVersion | None = None,
) -> bytes:
    """Synchronous, for a worker thread: the graph at `reference.commit` with its pinned
    library closure (PG-5) and the tool versions its items pin that no tree holds, as `use`
    reads it, from the cache if it holds it. A `draft` stands in for its item's version at the
    commit, or joins as a new item: the graph a save would give, built without the cache, for
    the editor's check (reviews.md R-3)."""
    libraries = library_closure(context, reference)
    inputs = (
        use.value,
        project_id,
        tuple(str(library.version) for library in libraries),
        tuple(
            sorted(
                (str(module), kind.value, tuple(sorted(map(str, users))))
                for module, by_kind in curators.items()
                for kind, users in by_kind.items()
            )
        ),
    )
    cache = context.process_graphs
    iris = context.instance_iris

    def items_at(version: CollectionVersionRef) -> ModuleItems:
        stored = module_items(context.open_store(version.collection_id), version.commit)
        if draft is None or version != reference:
            return stored
        item_id = draft.reference.item_id
        versions = (*(other for other in stored.versions if other.reference.item_id != item_id),)
        return replace(stored, versions=(*versions, draft))

    def quads_of(version: ProcessItemVersion) -> tuple[Quad, ...]:
        if version is draft:
            return item_version_quads(version, iris)
        return cache.version_quads(version.reference, lambda: item_version_quads(version, iris))

    def build() -> bytes:
        own = items_at(reference)
        held = {library.version: items_at(library.version) for library in libraries}
        graph_input = ProcessGraphInput(
            content_version=reference,
            project_id=project_id,
            versions=own.versions,
            types=version_types(context, reference),
            curators=curators.get(project_id, {}),
            libraries=tuple(
                LibraryGraphInput(
                    project_id=library.project_id,
                    content_version=library.version,
                    versions=held[library.version].versions,
                    curators=curators.get(library.project_id, {}),
                    resources=held[library.version].resources,
                )
                for library in libraries
            ),
            resources=own.resources,
            builtin_tools=context.step_catalogue.listing().builtin_tools,
        )
        pinned_items = _read_items(context, reference, graph_input)
        used = for_use(replace(graph_input, pinned_items=pinned_items), use)
        return process_graph(used, iris, quads_of)

    return build() if draft is not None else cache.graph(reference, inputs, build)


def _read_items(
    context: ContentContext, reference: CollectionVersionRef, graph_input: ProcessGraphInput
) -> dict[VersionRef, ProcessContent | None]:
    """Pinned definitions, read where a run reads a pin: in the content version,
    then the libraries it pins (PG-5). A pin no repository holds stays a reference; the
    definition checks refuse it."""
    modules = searched_modules(context, reference)
    read = definition_reader(modules, context.item_files)
    found: dict[VersionRef, ProcessContent | None] = {}
    while pins := unheld_pins(replace(graph_input, pinned_items=found)):
        for pin in pins:
            found[pin] = read(pin)
    return found


@dataclass(frozen=True, slots=True)
class ModuleItems:
    """What the process graph describes of one module's tree (Q08)."""

    versions: tuple[ProcessItemVersion, ...]
    """Every process item, parsed."""
    resources: tuple[DescribedResource, ...]
    """Every ontology module, shapes graph, question, example and derivation rule."""


def module_items(store: VersionStore, commit: GitObjectId) -> ModuleItems:
    """The items at the commit the graph describes, by kind and then by item ID."""
    versions: list[ProcessItemVersion] = []
    resources: list[DescribedResource] = []
    for item_file in list_item_files(store, commit):
        kind = item_file.location.kind
        reference = VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
        if kind in PROCESS_ITEM_KINDS:
            definition = parse_definition(required_blob(store, item_file.file.blob))
            versions.append(ProcessItemVersion(reference=reference, content=definition.content))
        elif kind in RESOURCE_KINDS:
            content = required_blob(store, item_file.file.blob)
            resources.append(described_resource(reference, kind, content))
    return ModuleItems(tuple(versions), tuple(resources))
