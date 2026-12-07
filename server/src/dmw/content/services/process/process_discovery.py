"""Search, reverse usages and work boards at the caller's bound content version: every
read of the project's catalogue of items."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.discovery.library_search import list_items, search_items
from dmw.content.process.discovery.ranking import rank_items
from dmw.content.process.work_items.boards import (
    WORK_BOARD_SCHEMA,
    BoardCard,
    WorkBoard,
    board_columns,
    work_item_status,
)
from dmw.content.process.workflow_offers import ListedWorkflow, offered_workflows
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import read_item_version
from dmw.content.search.query import parse_search_query
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import version_types
from dmw.content.services.process.project_libraries import library_closure
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.process.discovery.index import ProcessIndex, ProcessUsage
    from dmw.content.process.discovery.library_search import FoundItem
    from dmw.content.process.discovery.ranking import DiscoverableItem, RankedItem
    from dmw.content.process.work_items.boards import ShownColumn
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef


class ProcessDiscoveryService:
    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def find(
        self,
        version: CollectionVersionRef,
        query: str,
        *,
        kinds: Sequence[ProjectItemKind] | None = None,
        limit: int = 10,
    ) -> tuple[RankedItem, ...]:
        self._context.checked_page_size(limit)
        if len(query) > self._context.maximum_search_query_characters:
            raise DmwError(ErrorCode.INVALID_VALUE, "The search query is too long.")
        items = (item for item in await self._usable_items(version) if _matches_kind(item, kinds))
        return rank_items(query, items, limit=limit)

    async def search(
        self,
        version: CollectionVersionRef,
        query: str,
        *,
        kinds: Sequence[ProjectItemKind] | None = None,
        schemas: Sequence[str] | None = None,
        limit: int = 20,
    ) -> tuple[FoundItem, ...]:
        """The library search (F38): items matching `query` in DMW's one search syntax, of
        `kinds` (any item kind named, as an item selector may read any) or, without
        `kinds`, the process items; for artifacts, optionally of the content `schemas`. A
        blank query lists those items by name, so a filter by type works without words."""
        self._context.checked_page_size(limit)
        maximum = self._context.maximum_search_query_characters
        parsed = parse_search_query(query) if len(query) <= maximum else None
        if parsed is None and (len(query) > maximum or query.strip()):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"A search query has 1 to {maximum} characters and at least one word.",
                details={"field": "query", "setting": "content.maximum_search_query_characters"},
            )
        items = (
            item
            for item in await self._usable_items(version)
            if _matches_kind(item, kinds)
            and (schemas is None or item.details.get("schema") in schemas)
        )
        if parsed is None:
            return list_items(items, limit=limit)
        return search_items(parsed, query, items, limit=limit)

    async def usages(self, version: CollectionVersionRef, ref: str) -> tuple[ProcessUsage, ...]:
        """A bare ID matches all pins; an exact version matches only that version. The
        project's own consumers first, then those of the library versions it pins, nearest
        first, as `_usable_items` lists them: a library item a project derives has consumers
        in the library too (B5)."""
        key = str(VersionRef.parse(ref)) if "@" in ref else str(ItemId.parse(ref))
        context = self._context
        libraries = await in_worker_thread(lambda: library_closure(context, version))
        found = list((await self.index_at(version)).usages.get(key, ()))
        for library in libraries:
            found.extend(
                replace(usage, library=library.project_id)
                for usage in (await self.index_at(library.version)).usages.get(key, ())
            )
        return tuple(found)

    async def work_board(
        self, version: CollectionVersionRef, board_item: ItemId
    ) -> tuple[VersionRef, WorkBoard, tuple[ShownColumn, ...]]:
        """The board version read, its declaration and its columns of cards, all at `version`.
        Only the project's own items are cards: a board tracks its project's work, not that of
        the libraries it pins."""
        items = (await self.index_at(version)).items
        board = next((item for item in items if item.reference.item_id == board_item), None)
        if board is None or _schema(board) != WORK_BOARD_SCHEMA:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project has no work board with this ID at this version.",
                details={"item_id": str(board_item), "content_version": str(version)},
            )
        context = self._context

        def read(reference: VersionRef) -> ArtifactContent:
            store = context.open_store(version.collection_id)
            found = read_item_version(store, reference, context.item_files)
            if not isinstance(found, ProcessItemVersion) or not isinstance(
                found.content, ArtifactContent
            ):
                raise DmwError(
                    ErrorCode.STORED_CONTENT_INVALID,
                    "A listed artifact could not be read.",
                    details={"reference": str(reference)},
                )
            return found.content

        declaration = WorkBoard.model_validate(
            (await in_worker_thread(lambda: read(board.reference))).content
        )
        members = [item for item in items if _schema(item) == declaration.item_schema]
        contents = await in_worker_thread(lambda: [read(item.reference) for item in members])
        cards = (
            BoardCard(
                reference=item.reference,
                name=content.name,
                description=content.description,
                status=work_item_status(declaration.item_schema, content.content),
            )
            for item, content in zip(members, contents, strict=True)
        )
        return board.reference, declaration, board_columns(declaration, cards)

    async def _usable_items(self, version: CollectionVersionRef) -> list[DiscoverableItem]:
        """The items a project can use at a content version: its own, then those of the
        library versions it pins, nearest first (PG-5), as a run there resolves them; of their
        Workflows, those the project offers (`offered_workflows`: one per name, its own before
        a library's)."""
        context = self._context
        libraries = await in_worker_thread(lambda: library_closure(context, version))
        modules: list[tuple[ProjectId | None, tuple[DiscoverableItem, ...]]] = [
            (None, (await self.index_at(version)).items),
            *[
                (library.project_id, (await self.index_at(library.version)).items)
                for library in libraries
            ],
        ]
        offered = offered_workflows(
            ListedWorkflow(item.reference, item.name, library)
            for library, items in modules
            for item in items
            if item.kind is ProjectItemKind.WORKFLOW
        )
        return [
            item
            for _library, items in modules
            for item in items
            if item.kind is not ProjectItemKind.WORKFLOW or item.reference in offered
        ]

    async def index_at(self, version: CollectionVersionRef) -> ProcessIndex:
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        context = self._context

        def index() -> ProcessIndex:
            store = context.open_store(version.collection_id)
            return context.process_indexes.at(
                version,
                store,
                context.item_files,
                context.step_catalogue,
                version_types(context, version, store),
            )

        return await in_worker_thread(index)


def _matches_kind(item: DiscoverableItem, kinds: Sequence[ProjectItemKind] | None) -> bool:
    """Default to process definitions; an explicit kind may name any project item."""
    return item.kind.is_process_definition if kinds is None else item.kind in kinds


def _schema(item: DiscoverableItem) -> str | None:
    schema = item.details.get("schema")
    return schema if item.kind is ProjectItemKind.ARTIFACT and isinstance(schema, str) else None
