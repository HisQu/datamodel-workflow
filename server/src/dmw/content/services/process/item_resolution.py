"""Resolving item selectors at a model version (W-5, process-governance.md PG-5): a floating
selector as of that version, a role through the project's bindings, a pinned one as it is.
The project's own content is searched first, then the library versions it pins. The turn
records what a selector resolved to.

A base of `ProcessItemService`, kept apart so each file stays one concern.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import ProcessItemVersion, RdfItemVersion
from dmw.content.process.definition_values import (
    FloatingItemSelector,
    PinnedItemSelector,
    RoleItemSelector,
)
from dmw.content.process.value_kinds import ItemValue
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef


class ItemResolution:
    """Selector resolution over the project's content and its pinned libraries."""

    __slots__ = ()
    _context: ContentContext
    _libraries: ProjectLibraryService
    _project_content: ProjectContentService

    async def resolve_item(
        self, version: CollectionVersionRef, selector: ItemSelector, kind: ProjectItemKind
    ) -> VersionRef:
        """The exact item version a selector names at a model version, if it is an item of
        `kind`: a floating one as of that version, a role through the project's bindings
        there, a pinned one as it is. The project's content is searched first, then the
        library versions it pins (PG-5). `RESOURCE_NOT_FOUND` otherwise."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        if isinstance(selector, RoleItemSelector):
            item_id = await self._libraries.resolve_role(version, selector.role)
            selector = FloatingItemSelector(item=str(item_id))
        searched = await self._searched_versions(version)
        named = selector

        def resolve() -> VersionRef | None:
            for module_version in searched:
                found = self._resolve_in(module_version, named, kind)
                if found is not None:
                    return found
            return None

        try:
            resolved = await in_worker_thread(resolve)
        except DmwError as error:
            if error.code is not ErrorCode.STORED_CONTENT_INVALID:
                raise
            resolved = None
        if resolved is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                f"The data model version has no {kind.value.replace('_', ' ')} for this selector.",
                details={"resource_kind": "item", "item_kind": kind.value},
            )
        return resolved

    def _resolve_in(
        self,
        version: CollectionVersionRef,
        selector: FloatingItemSelector | PinnedItemSelector,
        kind: ProjectItemKind,
    ) -> VersionRef | None:
        store = self._context.open_store(version.collection_id)
        if isinstance(selector, PinnedItemSelector):
            reference = selector.reference
            content = store.read_blob(reference.version)
            if content is None:
                return None
            item_version = self._context.item_files.item_version(reference, content)
            return reference if item_version.kind is kind else None
        stored = next(
            (
                found
                for path in item_paths(kind, selector.item_id)
                if (found := store.read_file(version.commit, path)) is not None
            ),
            None,
        )
        return None if stored is None else VersionRef(item_id=selector.item_id, version=stored.blob)

    async def _searched_versions(
        self, version: CollectionVersionRef
    ) -> tuple[CollectionVersionRef, ...]:
        """The model version, then the library versions it pins, nearest first."""
        libraries = await self._libraries.library_versions(version)
        return (version, *(library.version for library in libraries))

    async def proposal_target(self, project_id: ProjectId, selector: ItemSelector) -> ItemId:
        """The project item a tool step proposes into: the one named, or the item the
        project's latest bindings give the role (PG-5)."""
        if not isinstance(selector, RoleItemSelector):
            return selector.item_id
        latest = await self._project_content.latest_version(project_id)
        return await self._libraries.resolve_role(latest, selector.role)

    async def find_item(self, version: CollectionVersionRef, item_id: ItemId) -> VersionRef:
        """The version an item of any kind has at a model version, or in a library version
        it pins; `RESOURCE_NOT_FOUND` if none holds such an item."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        searched = await self._searched_versions(version)

        def resolve() -> VersionRef | None:
            for module_version in searched:
                store = self._context.open_store(module_version.collection_id)
                for kind in ProjectItemKind:
                    for path in item_paths(kind, item_id):
                        stored = store.read_file(module_version.commit, path)
                        if stored is not None:
                            return VersionRef(item_id=item_id, version=stored.blob)
            return None

        reference = await in_worker_thread(resolve)
        if reference is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The data model version has no item with this ID.",
                details={"resource_kind": "item", "item_id": str(item_id)},
            )
        return reference

    async def item_value(self, version: CollectionVersionRef, selector: ItemSelector) -> ItemValue:
        """The item a selector names at a model version, of whatever kind, as an `item`
        value: `{ref, kind, content}` with the content as the API shows it (P-6)."""
        match selector:
            case PinnedItemSelector():
                reference = selector.reference
            case FloatingItemSelector():
                reference = await self.find_item(version, selector.item_id)
            case RoleItemSelector():
                bound = await self._libraries.resolve_role(version, selector.role)
                reference = await self.find_item(version, bound)
        item_version = await self._project_content.open_item(reference)
        return ItemValue(
            ref=str(reference), kind=item_version.kind, content=item_content_json(item_version)
        )


def item_content_json(item_version: ProjectItemVersion) -> JsonValue:
    """An item version's content as the API shows it."""
    match item_version:
        case RdfItemVersion():
            return {
                "kind": item_version.kind.value,
                "name": item_version.name,
                "turtle": item_version.turtle,
            }
        case ProcessItemVersion():
            dumped: JsonValue = item_version.content.model_dump(mode="json", by_alias=True)
            return dumped
        case _:
            content: JsonValue = item_version.content.model_dump(mode="json", by_alias=True)
            return content
