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
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_values import (
    FloatingItemSelector,
    PinnedItemSelector,
    RoleItemSelector,
)
from dmw.content.process.value_kinds import ItemValue
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.project_repository import item_version_from
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.term_alignment.upstream_modules import shown_artifact
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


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
        named = selector

        def resolve() -> VersionRef | None:
            modules = searched_modules(self._context, version)
            if isinstance(named, FloatingItemSelector):
                return modules.stored_item((kind,), named.item_id)
            reference = named.reference
            found = item_version_from(modules.read_blob, reference, self._context.item_files)
            return reference if found is not None and found.kind is kind else None

        resolved = await in_worker_thread(resolve)
        if resolved is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                f"The content version has no {kind.value.replace('_', ' ')} for this selector.",
                details={"resource_kind": "item", "item_kind": kind.value},
            )
        return resolved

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

        def resolve() -> VersionRef | None:
            return searched_modules(self._context, version).stored_item(ProjectItemKind, item_id)

        reference = await in_worker_thread(resolve)
        if reference is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The content version has no item with this ID.",
                details={"resource_kind": "item", "item_id": str(item_id)},
            )
        return reference

    async def item_reference(
        self, version: CollectionVersionRef, selector: ItemSelector
    ) -> VersionRef:
        """The exact version of the item, of whatever kind, a selector names at a model
        version: what `item_value` reads, and what a maintained item's build reads (ADR-0044)."""
        match selector:
            case PinnedItemSelector():
                return selector.reference
            case FloatingItemSelector():
                return await self.find_item(version, selector.item_id)
            case RoleItemSelector():
                bound = await self._libraries.resolve_role(version, selector.role)
                return await self.find_item(version, bound)

    async def item_value(self, version: CollectionVersionRef, selector: ItemSelector) -> ItemValue:
        """The item a selector names at a model version, of whatever kind, as an `item`
        value: `{ref, kind, content}` with the content as the API shows it (P-6)."""
        reference = await self.item_reference(version, selector)
        return item_value_of(await self._project_content.open_item(reference))


def item_value_of(item_version: ProjectItemVersion) -> ItemValue:
    """An opened item version as an `item` value, its content as the API shows it (P-6)."""
    return ItemValue(
        ref=str(item_version.reference),
        kind=item_version.kind,
        content=item_content_json(item_version),
    )


def item_content_json(item_version: ProjectItemVersion) -> JsonValue:
    """An item version's content as the API shows it: an artifact by `shown_artifact`."""
    match item_version:
        case RdfItemVersion():
            return {
                "kind": item_version.kind.value,
                "name": item_version.name,
                "turtle": item_version.turtle,
            }
        case ProcessItemVersion():
            shown = item_version.content
            if isinstance(shown, ArtifactContent):
                shown = shown_artifact(shown)
            dumped: JsonValue = shown.model_dump(mode="json", by_alias=True)
            return dumped
        case _:
            content: JsonValue = item_version.content.model_dump(mode="json", by_alias=True)
            return content
