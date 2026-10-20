"""Process items at exact versions: prompts, label lists, steps, Workflows, tools, skills
and artifacts (W-12, processes.md).

Opening checks the item's kind, so a step's reference never opens a prompt. Resolving an
`ItemSelector` turns a floating selector into the version the item has at a model
version, and checks a pinned one belongs there; the turn records what it got (W-5).
`is_reviewed` says whether a version was ever merged into `main` (P-5); `flatten_workflow`
gives a Workflow version's flattened steps (P-13); `validate_definition` runs every check
of a commit without committing (P-12); `render_skill` gives a skill's Agent Skills folder
(P-8); `step_catalogue` lists what steps may name (W-12).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.content.model.change_sets import ChangeSetState
from dmw.content.model.collections import CollectionKind
from dmw.content.model.project_items import ProcessItemVersion, RdfItemVersion
from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.process.capability_overrides import CapabilityOverridesContent
from dmw.content.process.definition_files import parse_definition
from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.prompts import PromptContent
from dmw.content.process.skill_rendering import BundledToolSummary, render_skill
from dmw.content.process.skills import BundledArtifact, BundledTool, SkillContent
from dmw.content.process.steps import StepContent
from dmw.content.process.tools import ToolContent
from dmw.content.process.values import ItemValue
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.project.project_repository import list_item_files, required_blob
from dmw.content.reviews.model import ReviewDecisionKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process_repository import (
    is_reviewed,
    merge_that_introduced,
    read_definition,
    validation_problems,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.model.change_sets import ChangeSetRecord
    from dmw.content.model.project_items import ProjectItemVersion
    from dmw.content.process.catalogue import StepCatalogueListing
    from dmw.content.process.definition_checks import DefinitionProblem
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.process.flattening import FlatWorkflow
    from dmw.content.process.skill_rendering import RenderedSkill
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project_content import ProjectContentService
    from dmw.kernel.ids import ItemId, ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef, GitObjectId


@dataclass(frozen=True, slots=True)
class ItemReview:
    """Who brought an item version into `main`: the change set's author and the reviewers
    who approved the merged head (the author among them when they reviewed their own)."""

    author: UserId
    reviewers: tuple[UserId, ...]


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


@dataclass(frozen=True, slots=True)
class StoredCapabilityOverrides:
    reference: VersionRef
    content: CapabilityOverridesContent


@final
class ProcessItemService:
    __slots__ = ("_context", "_project_content")

    def __init__(self, context: ContentContext, project_content: ProjectContentService) -> None:
        self._context = context
        self._project_content = project_content

    async def reference_for(
        self, project_id: ProjectId, item_id: ItemId, content: AnyItemContent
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

    async def open_tool(self, reference: VersionRef) -> ToolContent:
        content = await self._open(reference, ProjectItemKind.TOOL)
        if not isinstance(content, ToolContent):
            raise _wrong_kind(reference, ProjectItemKind.TOOL)
        return content

    async def open_skill(self, reference: VersionRef) -> SkillContent:
        content = await self._open(reference, ProjectItemKind.SKILL)
        if not isinstance(content, SkillContent):
            raise _wrong_kind(reference, ProjectItemKind.SKILL)
        return content

    async def open_artifact(self, reference: VersionRef) -> ArtifactContent:
        content = await self._open(reference, ProjectItemKind.ARTIFACT)
        if not isinstance(content, ArtifactContent):
            raise _wrong_kind(reference, ProjectItemKind.ARTIFACT)
        return content

    async def open_definition(self, reference: VersionRef) -> ProcessContent:
        """Any process item version: prompt, label list, step, Workflow, tool, skill or
        artifact."""
        item_version = await self._project_content.open_item(reference)
        if not isinstance(item_version, ProcessItemVersion):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No process item version matches this reference.",
                details={"resource_kind": "item_version", "reference": str(reference)},
            )
        return item_version.content

    async def tool_file(self, reference: VersionRef) -> bytes:
        """A tool version's file, byte for byte, for the connector (P-6)."""
        await self.open_tool(reference)
        record = await self._project_content.collection_of_item(reference.item_id)
        store = self._context.open_store(record.collection_id)
        return required_blob(store, reference.version)

    async def is_reviewed(self, reference: VersionRef, kind: ProjectItemKind) -> bool:
        """Whether this item version was merged into its project's `main` (P-5)."""
        record = await self._project_content.collection_of_item(reference.item_id)
        main_branch = self._context.main_branch

        def reviewed() -> bool:
            store = self._context.open_store(record.collection_id)
            head = store.read_reference(main_branch)
            return head is not None and is_reviewed(store, head, kind, reference)

        return await in_worker_thread(reviewed)

    async def flatten_workflow(self, reference: VersionRef) -> FlatWorkflow:
        """The Workflow version's steps as one sequence; `DEFINITION_INVALID` if its tree
        does not resolve or is deeper than `content.maximum_workflow_depth`."""
        record = await self._project_content.collection_of_item(reference.item_id)
        codec = self._context.item_files
        return await in_worker_thread(
            lambda: flatten_workflow(
                reference,
                lambda pinned: read_definition(
                    self._context.open_store(record.collection_id), codec, pinned
                ),
                maximum_depth=codec.definition_limits.maximum_workflow_depth,
            )
        )

    async def validate_definition(
        self,
        project_id: ProjectId,
        item_id: ItemId,
        content: JsonValue,
        *,
        at_commit: GitObjectId | None = None,
    ) -> list[DefinitionProblem]:
        """Every problem saving `content` as item `item_id` on top of `main` would report,
        or on top of `at_commit` (a Thread's bound content version, which may be a change
        set's head); empty if none. Commits nothing (P-12)."""
        collection = await self._project_content.find_project_content(project_id)
        main_branch = self._context.main_branch

        def problems() -> list[DefinitionProblem]:
            store = self._context.open_store(collection.collection_id) if collection else None
            head = (at_commit or store.read_reference(main_branch)) if store else None
            if store is not None and head is None:
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "The project content repository has no main branch.",
                    details={"resource_kind": "project_content"},
                )
            return validation_problems(
                content,
                store=store,
                main_head=head,
                codec=self._context.item_files,
                catalogue=self._context.step_catalogue,
                item_id=item_id,
            )

        return await in_worker_thread(problems)

    def step_catalogue(self) -> StepCatalogueListing:
        """What steps may name: DMW tools, selector versions, compaction methods and
        built-in tools (W-12), as the forms offer them (authoring-ui AU-9)."""
        return self._context.step_catalogue.listing()

    async def render_skill(
        self, reference: VersionRef, version: CollectionVersionRef
    ) -> RenderedSkill:
        """The skill's Agent Skills folder, its floating artifacts resolved as of the
        model version `version` (P-8)."""
        skill = await self.open_skill(reference)
        artifacts: dict[str, str] = {}
        tools: list[BundledToolSummary] = []
        for bundled in skill.files:
            if isinstance(bundled, BundledTool):
                tool_reference = VersionRef.parse(bundled.tool)
                tool = await self.open_tool(tool_reference)
                tools.append(
                    BundledToolSummary(
                        path=bundled.path,
                        reference=tool_reference,
                        name=tool.name,
                        description=tool.description,
                    )
                )
            elif isinstance(bundled, BundledArtifact):
                artifact_reference = await self.resolve_item(
                    version, bundled.artifact, ProjectItemKind.ARTIFACT
                )
                artifacts[bundled.path] = _artifact_text(
                    await self.open_artifact(artifact_reference)
                )
        return render_skill(reference, skill, artifacts, tuple(tools))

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
            stored = next(
                (
                    found
                    for path in item_paths(kind, selector.item_id)
                    if (found := store.read_file(version.commit, path)) is not None
                ),
                None,
            )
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

    async def find_item(self, version: CollectionVersionRef, item_id: ItemId) -> VersionRef:
        """The version an item of any kind has at a model version; `RESOURCE_NOT_FOUND` if
        the version holds no such item."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)

        def resolve() -> VersionRef | None:
            store = self._context.open_store(version.collection_id)
            for kind in ProjectItemKind:
                for path in item_paths(kind, item_id):
                    stored = store.read_file(version.commit, path)
                    if stored is not None:
                        return VersionRef(item_id=item_id, version=stored.blob)
            return None

        reference = await in_worker_thread(resolve)
        if reference is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The model version has no item with this ID.",
                details={"resource_kind": "item", "item_id": str(item_id)},
            )
        return reference

    async def merged_change_set_of(self, reference: VersionRef) -> ChangeSetRecord | None:
        """The merged change set that brought this item version into `main`, if any: its
        origin names the Thread entries it came from (reviews.md R-8, processes.md P-13)."""
        collection = await self._project_content.collection_of_item(reference.item_id)
        item_version = await self._project_content.open_item(reference)
        main_branch = self._context.main_branch

        def introduced() -> GitObjectId | None:
            store = self._context.open_store(collection.collection_id)
            head = store.read_reference(main_branch)
            if head is None:
                return None
            return merge_that_introduced(store, head, item_version.kind, reference)

        commit = await in_worker_thread(introduced)
        if commit is None:
            return None
        merged = await self._context.records.change_sets.list_for_collection(
            collection.collection_id, ChangeSetState.MERGED, self._context.maximum_listed_items
        )
        return next(
            (
                record
                for record in merged
                if record.merge is not None and record.merge.merge_commit == commit
            ),
            None,
        )

    async def item_review(self, reference: VersionRef) -> ItemReview | None:
        """The author and approving reviewers of the change set that merged this version;
        `None` for a version that reached `main` without one (seeded content). Shown to a
        PC owner before a tool version first runs there (security review H-1)."""
        merged = await self.merged_change_set_of(reference)
        if merged is None or merged.merge is None:
            return None
        head = merged.merge.change_set_head
        decisions = await self._context.records.review_decisions.list_for(merged.change_set_id)
        approvers = (
            decision.reviewer
            for decision in decisions
            if decision.kind is ReviewDecisionKind.APPROVE and decision.reviewed_head == head
        )
        return ItemReview(author=merged.opened_by, reviewers=tuple(dict.fromkeys(approvers)))

    async def item_value(self, version: CollectionVersionRef, selector: ItemSelector) -> ItemValue:
        """The item a selector names at a model version, of whatever kind, as an `item`
        value: `{ref, kind, content}` with the content as the API shows it (P-6)."""
        reference = (
            selector.reference
            if isinstance(selector, PinnedItemSelector)
            else await self.find_item(version, selector.item_id)
        )
        item_version = await self._project_content.open_item(reference)
        return ItemValue(
            ref=str(reference), kind=item_version.kind, content=item_content_json(item_version)
        )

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

    async def capability_overrides(
        self, version: CollectionVersionRef
    ) -> tuple[StoredCapabilityOverrides, ...]:
        """Every `capability_overrides` item of a model version (capabilities.md CAP-4)."""
        await self._context.collection(version.collection_id, CollectionKind.PROJECT_CONTENT)

        def read_overrides() -> tuple[StoredCapabilityOverrides, ...]:
            store = self._context.open_store(version.collection_id)
            stored: list[StoredCapabilityOverrides] = []
            for item_file in list_item_files(store, version.commit):
                if item_file.location.kind is not ProjectItemKind.CAPABILITY_OVERRIDES:
                    continue
                content = parse_definition(required_blob(store, item_file.file.blob)).content
                if isinstance(content, CapabilityOverridesContent):
                    reference = VersionRef(
                        item_id=item_file.location.item_id, version=item_file.file.blob
                    )
                    stored.append(StoredCapabilityOverrides(reference=reference, content=content))
            return tuple(stored)

        return await in_worker_thread(read_overrides)

    async def _open(self, reference: VersionRef, kind: ProjectItemKind) -> ProcessContent:
        item_version = await self._project_content.open_item(reference)
        if not isinstance(item_version, ProcessItemVersion) or item_version.kind is not kind:
            raise _wrong_kind(reference, kind)
        return item_version.content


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


def _artifact_text(artifact: ArtifactContent) -> str:
    if artifact.media_type is ArtifactMediaType.MARKDOWN and isinstance(artifact.content, str):
        return artifact.content
    return json.dumps(artifact.content, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def _wrong_kind(reference: VersionRef, kind: ProjectItemKind) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        f"No {kind.value.replace('_', ' ')} version matches this reference.",
        details={"resource_kind": "item_version", "reference": str(reference)},
    )
