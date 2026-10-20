"""The process graph of a content version (process-governance.md PG-2): read the process
items at a commit, describe each one (cached per blob) and the whole (cached per content
version). Derived data: nothing is written.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.model.collections import CollectionKind
from dmw.content.model.project_items import ProcessItemVersion
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.graph.item_triples import PROCESS_ITEM_KINDS, item_version_quads
from dmw.content.process.graph.process_graph import ProcessGraphInput, process_graph
from dmw.content.project.project_repository import list_item_files, required_blob
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId


@final
class ProcessGraphService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def process_graph(self, reference: CollectionVersionRef) -> bytes:
        """The graph of a project content version as canonical N-Triples; the caller has
        checked `read_project`. `RESOURCE_NOT_FOUND` for an unknown collection or commit."""
        record = await self._context.collection(
            reference.collection_id, CollectionKind.PROJECT_CONTENT
        )
        store = self._context.open_store(reference.collection_id)
        curators = await self._context.project_curators.curators_by_kind(record.project_id)

        def read_graph() -> bytes:
            if store.commit_summary(reference.commit) is None:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "The project content has no version with this commit.",
                    details={"resource_kind": "collection_version", "version": str(reference)},
                )
            return process_graph_at(self._context, store, reference, record.project_id, curators)

        return await in_worker_thread(read_graph)


def process_graph_at(
    context: ContentContext,
    store: VersionStore,
    reference: CollectionVersionRef,
    project_id: ProjectId,
    curators: Mapping[ProjectItemKind, frozenset[UserId]],
) -> bytes:
    """Synchronous, for a worker thread: the graph at `reference.commit`, from the cache
    if it holds it."""
    inputs = tuple(
        sorted((kind.value, tuple(sorted(map(str, users)))) for kind, users in curators.items())
    )
    cache = context.process_graphs
    iris = context.instance_iris
    return cache.graph(
        reference,
        (project_id, inputs),
        lambda: process_graph(
            ProcessGraphInput(
                content_version=reference,
                project_id=project_id,
                versions=process_item_versions(store, reference.commit),
                curators=curators,
            ),
            iris,
            lambda version: cache.version_quads(
                version.reference, lambda: item_version_quads(version, iris)
            ),
        ),
    )


def process_item_versions(
    store: VersionStore, commit: GitObjectId
) -> tuple[ProcessItemVersion, ...]:
    """Every process item at the commit, parsed, by kind and then by item ID."""
    versions: list[ProcessItemVersion] = []
    for item_file in list_item_files(store, commit):
        kind = item_file.location.kind
        if kind not in PROCESS_ITEM_KINDS:
            continue
        definition = parse_definition(required_blob(store, item_file.file.blob))
        reference = VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
        versions.append(ProcessItemVersion(reference=reference, content=definition.content))
    return tuple(versions)
