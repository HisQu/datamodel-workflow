"""Process items at exact versions: prompts, label lists, steps and Workflows (W-12).

Opening checks the item's kind, so a step's reference never opens a prompt. Resolving an
`ItemSelector` turns a floating selector into the version the item has at a model
version, and checks a pinned one belongs there; the turn records what it got (W-5).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.model.collections import CollectionKind
from dmw.content.model.project_items import ProcessItemVersion
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.prompts import PromptContent
from dmw.content.process.steps import StepContent
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind, item_path
from dmw.content.project.project_repository import list_item_files, required_blob
from dmw.content.services.context import in_worker_thread
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project_content import ProjectContentService
    from dmw.kernel.ids import ItemId, ProjectId
    from dmw.kernel.refs import CollectionVersionRef


@dataclass(frozen=True, slots=True)
class WorkflowListingEntry:
    reference: VersionRef
    name: str
    description: str
    step_count: int


@dataclass(frozen=True, slots=True)
class WorkflowListing:
    """The Workflows of one model version, in creation order: a project's library."""

    version: CollectionVersionRef
    workflows: tuple[WorkflowListingEntry, ...]


@final
class ProcessItemService:
    __slots__ = ("_context", "_project_content")

    def __init__(self, context: ContentContext, project_content: ProjectContentService) -> None:
        self._context = context
        self._project_content = project_content

    async def reference_for(
        self, project_id: ProjectId, item_id: ItemId, content: ProcessContent
    ) -> VersionRef:
        """The version `content` gets as item `item_id`, before it is committed: blob IDs
        follow from the canonical file alone (D-2, D-4), so a definition can pin an item
        the same commit creates (reviews.md R-8). Raises what saving it would raise."""
        collection = await self._project_content.find_project_content(project_id)
        if collection is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The project has no content yet.",
                details={"resource_kind": "project_content", "project_id": str(project_id)},
            )
        file_content = self._context.item_files.serialise(item_id, content)
        store = self._context.open_store(collection.collection_id)
        return VersionRef(item_id=item_id, version=store.blob_id_of(file_content))

    async def open_prompt(self, reference: VersionRef) -> PromptContent:
        content = await self._open(reference, ProjectItemKind.PROMPT)
        if not isinstance(content, PromptContent):
            raise _wrong_kind(reference, ProjectItemKind.PROMPT)
        return content

    async def open_label_list(self, reference: VersionRef) -> LabelListContent:
        content = await self._open(reference, ProjectItemKind.LABEL_LIST)
        if not isinstance(content, LabelListContent):
            raise _wrong_kind(reference, ProjectItemKind.LABEL_LIST)
        return content

    async def open_step(self, reference: VersionRef) -> StepContent:
        content = await self._open(reference, ProjectItemKind.STEP)
        if not isinstance(content, StepContent):
            raise _wrong_kind(reference, ProjectItemKind.STEP)
        return content

    async def open_workflow(self, reference: VersionRef) -> WorkflowContent:
        content = await self._open(reference, ProjectItemKind.WORKFLOW)
        if not isinstance(content, WorkflowContent):
            raise _wrong_kind(reference, ProjectItemKind.WORKFLOW)
        return content

    async def resolve_item(
        self, version: CollectionVersionRef, selector: ItemSelector, kind: ProjectItemKind
    ) -> VersionRef:
        """The exact item version a selector names at a model version: a floating one as
        of that version, a pinned one as it is, if it is an item of `kind` in the same
        project content. `RESOURCE_NOT_FOUND` otherwise."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)

        def resolve() -> VersionRef | None:
            store = self._context.open_store(version.collection_id)
            if isinstance(selector, PinnedItemSelector):
                reference = selector.reference
                content = store.read_blob(reference.version)
                if content is None:
                    return None
                item_version = self._context.item_files.item_version(reference, content)
                return reference if item_version.kind is kind else None
            stored = store.read_file(version.commit, item_path(kind, selector.item_id))
            if stored is None:
                return None
            return VersionRef(item_id=selector.item_id, version=stored.blob)

        try:
            resolved = await in_worker_thread(resolve)
        except DmwError as error:
            if error.code is not ErrorCode.STORED_CONTENT_INVALID:
                raise
            resolved = None
        if resolved is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                f"The model version has no {kind.value.replace('_', ' ')} for this selector.",
                details={"resource_kind": "item", "item_kind": kind.value},
            )
        return resolved

    async def list_workflows(
        self, version: CollectionVersionRef, *, text_filter: str | None
    ) -> WorkflowListing:
        """The Workflows of a model version whose name or description contains the
        filter, ignoring case."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)
        needle = text_filter.casefold().strip() if text_filter else ""

        def read_listing() -> WorkflowListing:
            store = self._context.open_store(version.collection_id)
            entries: list[WorkflowListingEntry] = []
            for item_file in list_item_files(store, version.commit):
                if item_file.location.kind is not ProjectItemKind.WORKFLOW:
                    continue
                workflow = parse_definition(required_blob(store, item_file.file.blob)).content
                if not isinstance(workflow, WorkflowContent):
                    continue
                if needle and needle not in f"{workflow.name}\n{workflow.description}".casefold():
                    continue
                entries.append(
                    WorkflowListingEntry(
                        reference=VersionRef(
                            item_id=item_file.location.item_id, version=item_file.file.blob
                        ),
                        name=workflow.name,
                        description=workflow.description,
                        step_count=len(workflow.steps),
                    )
                )
            return WorkflowListing(version=version, workflows=tuple(entries))

        return await in_worker_thread(read_listing)

    async def _open(self, reference: VersionRef, kind: ProjectItemKind) -> ProcessContent:
        item_version = await self._project_content.open_item(reference)
        if not isinstance(item_version, ProcessItemVersion) or item_version.kind is not kind:
            raise _wrong_kind(reference, kind)
        return item_version.content


def _wrong_kind(reference: VersionRef, kind: ProjectItemKind) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        f"No {kind.value.replace('_', ' ')} version matches this reference.",
        details={"resource_kind": "item_version", "reference": str(reference)},
    )
