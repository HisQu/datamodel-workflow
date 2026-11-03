"""Synchronous reads for an item's page (authoring-ui AU-5, build plan M2-B5): which
versions of the item `main` held and the commit that brought each, and which process items
read it. Through the version store, for the item usage service's worker threads.

Readers are found the way the conflict check finds term users (`conflicts/item_usage.py`):
every item at a model version is read, and steps and Workflows through the versions they
pin. A step reads an item if a selector of its placeholders or tool inputs names it, or a
skill it offers bundles it; a skill if it bundles it; a Workflow if a step or sub-workflow
it pins reads it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.content.conflicts.item_usage import finding_item_of
from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_values import PinnedItemSelector, RoleItemSelector
from dmw.content.process.selectors import item_selectors_of
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.workflows import (
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
    pinned_versions,
)
from dmw.content.project.item_kinds import item_paths
from dmw.content.project.project_repository import list_item_files, read_item_version
from dmw.content.services.process.process_repository import MAXIMUM_REVIEWED_HISTORY
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.process.step_inputs import PlaceholderSource
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


class ItemReadKind(StrEnum):
    """How a reader reads the item."""

    SELECTOR = "selector"
    """A step's placeholder or tool input is filled by a selector that names it."""
    BUNDLED = "bundled"
    """A skill bundles it as a file."""
    SKILL = "skill"
    """An agent step offers a skill that bundles it."""
    STEP = "step"
    """A Workflow runs a step that reads it."""
    SUB_WORKFLOW = "sub_workflow"
    """A Workflow runs a sub-workflow that reads it."""


@dataclass(frozen=True, slots=True)
class ItemRead:
    kind: ItemReadKind
    selected_version: VersionRef | None
    """For selectors and bundles: the version they pin; `None` if they float, reading the
    version the Thread is bound to."""
    via: VersionRef | None
    """For skills, steps and sub-workflows: the pinned version that reads the item."""


@dataclass(frozen=True, slots=True)
class ItemReader:
    """An item at the model version that reads the item, and how."""

    kind: ProjectItemKind
    reference: VersionRef
    name: str
    read: ItemRead


@dataclass(frozen=True, slots=True)
class HeldVersion:
    """A version of the item that `main` held, and the oldest commit of the newest run of
    `main`'s first-parent history that holds it: the merge that brought it (P-13)."""

    reference: VersionRef
    introduced_in: GitObjectId


def held_versions(
    store: VersionStore, main_head: GitObjectId, kind: ProjectItemKind, item_id: ItemId
) -> list[HeldVersion]:
    """Every version of the item `main` held, newest first, each once."""
    paths = item_paths(kind, item_id)
    versions: dict[GitObjectId, GitObjectId] = {}
    run_blob: GitObjectId | None = None
    run_counts = False
    for commit in store.first_parent_history(main_head, MAXIMUM_REVIEWED_HISTORY):
        blob = next(
            (
                stored.blob
                for path in paths
                if (stored := store.read_file(commit.commit, path)) is not None
            ),
            None,
        )
        if blob != run_blob:
            run_blob = blob
            run_counts = blob is not None and blob not in versions
        if run_counts and blob is not None:
            versions[blob] = commit.commit
    return [
        HeldVersion(reference=VersionRef(item_id=item_id, version=blob), introduced_in=commit)
        for blob, commit in versions.items()
    ]


def item_readers(
    store: VersionStore, commit: GitObjectId, codec: ItemFileCodec, item_id: ItemId
) -> list[ItemReader]:
    """Every item at `commit` that reads the item, in the order items are listed."""
    scan = _ReadScan(store, codec, item_id)
    readers: list[ItemReader] = []
    for item_file in list_item_files(store, commit):
        reference = VersionRef(item_id=item_file.location.item_id, version=item_file.file.blob)
        version = read_item_version(store, reference, codec)
        if not isinstance(version, ProcessItemVersion):
            continue
        read = scan.read_of(reference)
        if read is not None:
            finding_item = finding_item_of(version)
            readers.append(
                ItemReader(
                    kind=finding_item.kind, reference=reference, name=finding_item.name, read=read
                )
            )
    return readers


class _ReadScan:
    """Whether item versions read the item, each version decided once."""

    __slots__ = ("_codec", "_decided", "_item_id", "_store")

    def __init__(self, store: VersionStore, codec: ItemFileCodec, item_id: ItemId) -> None:
        self._store = store
        self._codec = codec
        self._item_id = item_id
        self._decided: dict[VersionRef, ItemRead | None] = {}

    def read_of(self, reference: VersionRef) -> ItemRead | None:
        if reference not in self._decided:
            self._decided[reference] = None  # a pin cycle cannot recurse without end
            version = read_item_version(self._store, reference, self._codec)
            self._decided[reference] = (
                self._content_read(version.content)
                if isinstance(version, ProcessItemVersion)
                else None
            )
        return self._decided[reference]

    def _content_read(self, content: ProcessContent) -> ItemRead | None:
        match content:
            case StepContent(definition=AgentStepDefinition() as step):
                return self._named(_placeholder_selectors(step.placeholders.values())) or (
                    self._through(ItemReadKind.SKILL, (use.skill for use in step.skills))
                )
            case StepContent(definition=ToolStepDefinition() as step):
                return self._named(_placeholder_selectors(step.inputs.values()))
            case SkillContent(files=files):
                bundled = self._named(
                    bundle.artifact for bundle in files if isinstance(bundle, BundledArtifact)
                )
                return (
                    None
                    if bundled is None
                    else ItemRead(ItemReadKind.BUNDLED, bundled.selected_version, None)
                )
            case WorkflowContent(steps=steps):
                return self._through(
                    ItemReadKind.STEP, (use.step for use in steps if isinstance(use, StepUse))
                ) or self._through(
                    ItemReadKind.SUB_WORKFLOW,
                    (
                        pinned
                        for use in steps
                        if isinstance(use, SubWorkflowUse)
                        for pinned in pinned_versions(use)
                    ),
                )
            case _:
                return None

    def _named(self, selectors: Iterable[ItemSelector]) -> ItemRead | None:
        for selector in selectors:
            if not isinstance(selector, RoleItemSelector) and selector.item_id == self._item_id:
                pinned = selector.reference if isinstance(selector, PinnedItemSelector) else None
                return ItemRead(ItemReadKind.SELECTOR, selected_version=pinned, via=None)
        return None

    def _through(self, kind: ItemReadKind, pinned: Iterable[str]) -> ItemRead | None:
        for text in pinned:
            reference = VersionRef.parse(text)
            if self.read_of(reference) is not None:
                return ItemRead(kind, selected_version=None, via=reference)
        return None


def _placeholder_selectors(sources: Iterable[PlaceholderSource]) -> list[ItemSelector]:
    return [
        named
        for source in sources
        if isinstance(source, SelectorSource)
        for named in item_selectors_of(source.selector)
    ]
