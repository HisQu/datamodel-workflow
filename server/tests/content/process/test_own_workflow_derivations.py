"""F33's Derive on the project's own Workflow under the name rule (workflow-names WN-1: within
one content tree at most one current Workflow holds a name). Johannes, 4 Nov 06:51: "it needs to
update workflows versions and have them be versioned items that can be derived from the older
one, we need to keep it clean and simple". The orchestrator, 07:40: this replaces F33's and Sol
R4's expectation of a second Workflow under the same name. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, DeriveItem, ProjectItemKind
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.library_derivation_support import (
    AUTHOR,
    library_with_root,
    merged,
    pinning_project,
    proposed,
    sequence,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.process import WorkflowContent
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.ids import ProjectId


async def _own_process(content: ContentModule) -> tuple[ProjectId, WorkflowContent, VersionRef]:
    """A project pinning the fictional library, with its own Workflow running the library's."""
    library, version = await library_with_root(content)
    project = await pinning_project(content, library, version, runs=())
    own_content = sequence("Own process", {"key": "annotation", "workflow": str(library.flow)})
    view = await merged(content, project, [CreateItem(own_content)])
    own = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Own process"))
    return project, own_content, own


async def _derived_twice(
    content: ContentModule, project: ProjectId, derive: list[DeriveItem]
) -> ChangeSetView:
    """The first derivation proposed, the second committed on its head, as a retry after a
    failed answer saves it again."""
    first, again = derive
    view = await proposed(content, project, [first])
    return await content.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[again],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


@pytest.mark.asyncio
async def test_an_own_workflow_derived_under_its_own_name_is_its_next_version(
    content_module: ContentModule,
) -> None:
    """Spec: WN-1 and Johannes's words above. F33's Derive of the project's own Workflow, the
    source and the root, under its own name, is that Workflow's next version; saved again, it
    continues it. The version before stays as it was, for every Run pinned to it, and the next
    version names no version of itself as its source (the orchestrator's choice 1 of 4 Nov)."""
    project, own_content, own = await _own_process(content_module)
    copy_id = ItemId.generate()

    def derive(description: str) -> DeriveItem:
        changed = own_content.model_copy(update={"description": description})
        return DeriveItem(source=own, content=changed, within=own, item_id=copy_id)

    view = await _derived_twice(
        content_module,
        project,
        [derive("Runs the annotation once."), derive("Runs the annotation, then stops.")],
    )

    assert [(item.item_id, item.change) for item in view.diff.items] == [
        (own.item_id, FileChangeKind.MODIFIED)
    ]
    (next_version,) = (item.new for item in view.diff.items)
    assert next_version is not None
    saved = await content_module.process_items.open_workflow(next_version)
    assert (saved.description, saved.derived_from_workflows) == (
        "Runs the annotation, then stops.",
        (),
    )
    before = await content_module.process_items.open_workflow(own)
    assert before.description == own_content.description


@pytest.mark.asyncio
async def test_an_own_workflow_the_bindings_run_derived_under_its_own_name_is_its_next_version(
    content_module: ContentModule,
) -> None:
    """Spec: as above, for the project's own Workflow its bindings run (ADR-0037 D2), as the
    project's copy of a library root is once derived: the derivation would switch the bindings to
    its copy, but under its own name it is the Workflow's next version, so the bindings keep
    running the same Workflow and nothing else changes (Sol r1 S1)."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    root = await content_module.process_items.open_workflow(library.root)
    own_id = ItemId.generate()
    view = await merged(
        content_module,
        project,
        [DeriveItem(source=library.root, content=root, within=library.root, item_id=own_id)],
    )
    (own,) = (item.new for item in view.diff.items if item.item_id == own_id)
    assert own is not None
    changed = root.model_copy(update={"description": "Runs the annotation, then stops."})

    view = await proposed(
        content_module,
        project,
        [DeriveItem(source=own, content=changed, within=own, item_id=ItemId.generate())],
    )

    assert [(item.item_id, item.change) for item in view.diff.items] == [
        (own_id, FileChangeKind.MODIFIED)
    ]


@pytest.mark.asyncio
async def test_an_own_workflow_derived_under_a_new_name_is_a_separate_copy(
    content_module: ContentModule,
) -> None:
    """Spec: F33's Derive of the project's own Workflow (Sol R4), where the draft is renamed: no
    current Workflow holds its name, so it is a copy that records its source, while the original
    stays as it is; saved again, as a retry after a failed answer does, the copy gets its next
    version."""
    project, own_content, own = await _own_process(content_module)
    copy_id = ItemId.generate()

    def derive(description: str) -> DeriveItem:
        changed = own_content.model_copy(
            update={"name": "Own process, annotated once", "description": description}
        )
        return DeriveItem(source=own, content=changed, within=own, item_id=copy_id)

    view = await _derived_twice(
        content_module,
        project,
        [derive("Runs the annotation once."), derive("Runs the annotation, then stops.")],
    )

    assert [(item.item_id, item.change) for item in view.diff.items] == [
        (copy_id, FileChangeKind.ADDED)
    ]
    (copy,) = (item.new for item in view.diff.items)
    assert copy is not None
    saved = await content_module.process_items.open_workflow(copy)
    assert (saved.description, saved.derived_from_workflows) == (
        "Runs the annotation, then stops.",
        (own,),
    )
