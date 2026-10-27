"""What a project's steps and Workflows take and give, and which of them fit (ADR-0032 D2,
D3, D7; built provisionally, awaiting acceptance).

The one owner of the listings a picker shows (F36) and of the answer to "what fits".
Every listing reads the project's content version and the library versions it pins, as a
run at that version reads them (PG-5).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.process_listing import (
    ListedModule,
    ListingScope,
    StepListing,
    WorkflowListing,
    step_entries,
    workflow_entries,
)
from dmw.content.services.process.project_libraries import searched_modules

if TYPE_CHECKING:
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.kernel.refs import CollectionVersionRef


@final
class ProcessContractService:
    __slots__ = ("_context", "_libraries")

    def __init__(self, context: ContentContext, libraries: ProjectLibraryService) -> None:
        self._context = context
        self._libraries = libraries

    async def list_workflows(
        self, version: CollectionVersionRef, *, text_filter: str | None
    ) -> WorkflowListing:
        """The Workflows of a model version whose name or description contains the
        filter, ignoring case."""
        scope = await self._scope(version)
        needle = _needle(text_filter)

        def read_listing() -> WorkflowListing:
            searched = searched_modules(self._context, version)
            entries = workflow_entries(self._context, searched, scope, needle=needle)
            return WorkflowListing(version=version, workflows=tuple(entries))

        return await in_worker_thread(read_listing)

    async def list_steps(
        self, version: CollectionVersionRef, *, text_filter: str | None
    ) -> StepListing:
        """The steps a project can use at a model version, its own and its libraries',
        whose name or description contains the filter, ignoring case (F36)."""
        scope = await self._scope(version)
        needle = _needle(text_filter)

        def read_listing() -> StepListing:
            searched = searched_modules(self._context, version)
            entries = step_entries(self._context, searched, scope, needle=needle)
            return StepListing(version=version, steps=tuple(entries))

        return await in_worker_thread(read_listing)

    async def _scope(self, version: CollectionVersionRef) -> ListingScope:
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        libraries = await self._libraries.library_versions(version)
        own_bindings = await self._libraries.bindings(version)
        return ListingScope(
            version=version,
            modules=(
                ListedModule(version=version, library=None),
                *(ListedModule(version=pin.version, library=pin.project_id) for pin in libraries),
            ),
            named_workflows=frozenset(
                () if own_bindings is None else own_bindings.bindings.workflows
            ),
        )


def _needle(text_filter: str | None) -> str:
    return text_filter.casefold().strip() if text_filter else ""
