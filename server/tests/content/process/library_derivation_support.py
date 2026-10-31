"""Fixtures of the derivation tests (PK-12): a fictional library whose root runs its
annotation Workflow as a sub-workflow, a project that pins it, and the library's step
changed. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.bindings import BINDINGS_SCHEMA, ModuleKind, ProjectBindings
from dmw.content.public.process import ArtifactContent, StepContent, WorkflowContent
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.test_project_libraries import (
    ROLE,
    bindings_artifact,
    fictional_library,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ProjectEdit
    from dmw.content.public.versioning import FileChangeKind
    from dmw.kernel.refs import CollectionVersionRef

AUTHOR: Final = UserId.generate()
CHANGED: Final = "Mark the place names of one document with labels from the label list."
CHECK_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Check the entry",
            "description": "A participant checks the entry.",
            "instructions": "Check the entry.",
            "inputs": {},
            "response": {"kind": "text"},
        },
    }
)
"""A person step that takes no inputs, so a Workflow runs it unbound."""


async def proposed(
    content: ContentModule, project: ProjectId, edits: list[ProjectEdit]
) -> ChangeSetView:
    return await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional change",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


async def merged(
    content: ContentModule, project: ProjectId, edits: list[ProjectEdit]
) -> ChangeSetView:
    view = await proposed(content, project, edits)
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )
    return view


async def pinning(
    content: ContentModule, library: ProjectId, version: CollectionVersionRef
) -> ProjectId:
    """A project whose bindings pin `library` at `version` and nothing else."""
    project = ProjectId.generate()
    await merged(
        content,
        project,
        [CreateItem(bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)}))],
    )
    return project


def sequence(name: str, *uses: dict[str, str]) -> WorkflowContent:
    """A Workflow running each use in turn: a step (`step`) or a sub-workflow (`workflow`)."""
    steps = [
        {**use, "role": "main", "start": "automatic", "input_bindings": {}}
        if "step" in use
        else {**use, "role": "main"}
        for use in uses
    ]
    return WorkflowContent.model_validate(
        {
            "kind": "workflow",
            "name": name,
            "description": f"Runs {name.lower()}.",
            "structure": {"kind": "sequence"},
            "steps": steps,
            "exports": {},
            "derived_from": None,
        }
    )


def bindings_running(
    library: ProjectId, version: CollectionVersionRef, labels: str, workflows: tuple[str, ...]
) -> ArtifactContent:
    bindings = ProjectBindings.model_validate(
        {
            "libraries": {str(library): str(version)},
            "roles": {ROLE: labels.split("@", maxsplit=1)[0]},
            "workflows": list(workflows),
        }
    )
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional bindings",
            "description": "Pins the fictional library and binds its role.",
            "media_type": "application/json",
            "schema": BINDINGS_SCHEMA,
            "derived_from": [],
            "content": bindings.model_dump(mode="json"),
        }
    )


class Library:
    """A library whose root runs its annotation Workflow as a sub-workflow, so the step to
    change sits two library Workflows deep."""

    def __init__(self, project: ProjectId, step: str, flow: str, root: str) -> None:
        self.project = project
        self.step = VersionRef.parse(step)
        self.flow = VersionRef.parse(flow)
        self.root = VersionRef.parse(root)


async def library_with_root(content: ContentModule) -> tuple[Library, CollectionVersionRef]:
    library, _version, step, flow = await fictional_library(content)
    root_content = sequence("Fictional root", {"key": "inner", "workflow": flow})
    view = await merged(content, library, [CreateItem(root_content)])
    root = new_reference(view, ProjectItemKind.WORKFLOW, "Fictional root")
    return Library(library, step, flow, root), await content.project_content.latest_version(library)


async def pinning_project(
    content: ContentModule,
    library: Library,
    version: CollectionVersionRef,
    *,
    runs: tuple[str, ...],
) -> ProjectId:
    project = ProjectId.generate()
    view = await merged(content, project, [CreateItem(LABELS)])
    labels = new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name)
    await merged(
        content, project, [CreateItem(bindings_running(library.project, version, labels, runs))]
    )
    return project


async def changed_step(content: ContentModule, step: VersionRef) -> StepContent:
    stored = await content.process_items.open_step(step)
    return stored.model_copy(
        update={"definition": stored.definition.model_copy(update={"description": CHANGED})}
    )


def by_kind(view: ChangeSetView, kind: ProjectItemKind) -> list[tuple[FileChangeKind, VersionRef]]:
    return [(item.change, item.new) for item in view.diff.items if item.kind is kind and item.new]


async def newer_library_step(content: ContentModule, library: Library) -> VersionRef:
    """The library's step changed in the library itself: its newer version, which the library's
    Workflows don't pin."""
    view = await merged(
        content,
        library.project,
        [
            ReplaceItem(
                library.step.item_id,
                await changed_step(content, library.step),
                based_on=library.step.version,
            )
        ],
    )
    (moved,) = (item.new for item in view.diff.items if item.item_id == library.step.item_id)
    assert moved is not None
    return moved
