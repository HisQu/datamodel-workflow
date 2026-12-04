"""A library Workflow's copy under a name the project holds (workflow-names WN-1, WN-3a; the
orchestrator's decision of 25 Nov on E3): the save says whether it continues the project's
Workflow of that name or is new. Content refuses a new one whose name, as Content compares
names, one of the target tree's own Workflows holds, in a change set as on `main`, with the
typed rule `workflow_name_held`; a save that continues becomes that Workflow's next version.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.project import CreateItem, DeriveItem, ProjectItemKind, SaveIntent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.library_derivation_support import (
    AUTHOR,
    Library,
    by_kind,
    changed_step,
    library_with_root,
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


async def _with_open_workflow(
    content: ContentModule,
) -> tuple[Library, ProjectId, ChangeSetView]:
    """A project pinning the library, and an open change set that adds its own Workflow
    "Straße lesen"."""
    library, version = await library_with_root(content)
    project = await pinning_project(content, library, version, runs=())
    view = await proposed(
        content,
        project,
        [CreateItem(sequence("Straße lesen", {"key": "inner", "workflow": str(library.flow)}))],
    )
    return library, project, view


async def _copy_named(content: ContentModule, library: Library, name: str) -> WorkflowContent:
    stored = await content.process_items.open_workflow(library.root)
    return stored.model_copy(update={"name": name})


@pytest.mark.asyncio
async def test_a_copy_saved_as_new_under_a_name_the_chosen_change_set_holds_is_refused(
    content_module: ContentModule,
) -> None:
    """Spec: a copy saved as new into a change set whose own Workflow holds the name, compared
    as Content compares names ("STRASSE lesen" is "Straße lesen" casefolded), is refused with
    `definition_invalid`, rule `workflow_name_held`, naming that Workflow; nothing is
    written."""
    library, _project, view = await _with_open_workflow(content_module)
    copy = await _copy_named(content_module, library, "STRASSE lesen")

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[
                DeriveItem(source=library.root, content=copy, within=None, intent=SaveIntent.NEW)
            ],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    assert refused.value.details["rule"] == "workflow_name_held"
    assert refused.value.details["name"] == "Straße lesen"
    held = new_reference(view, ProjectItemKind.WORKFLOW, "Straße lesen")
    assert refused.value.details["workflow"] == str(held)
    unchanged = await content_module.project_change_sets.change_set_view(view.record.change_set_id)
    assert unchanged.diff.head == view.diff.head


@pytest.mark.asyncio
async def test_a_copy_that_continues_becomes_the_held_workflows_next_version(
    content_module: ContentModule,
) -> None:
    """Spec: WN-3a by the save's own intent: the same copy saved to continue is the change
    set's Workflow "Straße lesen" in its next version, no second Workflow."""
    library, _project, view = await _with_open_workflow(content_module)
    held = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Straße lesen"))
    copy = await _copy_named(content_module, library, "STRASSE lesen")

    view = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[
            DeriveItem(source=library.root, content=copy, within=None, intent=SaveIntent.CONTINUE)
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    ((_change, written),) = by_kind(view, ProjectItemKind.WORKFLOW)
    assert written.item_id == held.item_id
    assert (await content_module.process_items.open_workflow(written)).name == "STRASSE lesen"


@pytest.mark.asyncio
async def test_a_copy_saved_as_new_under_its_library_name_or_a_free_one_is_made(
    content_module: ContentModule,
) -> None:
    """Spec: ADR-0037 D7 and WN-3c: only the project's own Workflows hold names a new one is
    refused under; a copy keeping the library Workflow's name is the project's copy, and so
    is one under a name nobody holds."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    stored = await content_module.process_items.open_workflow(library.root)

    for name in (stored.name, "Read the street names"):
        view = await proposed(
            content_module,
            project,
            [
                DeriveItem(
                    source=library.root,
                    content=await _copy_named(content_module, library, name),
                    within=None,
                    intent=SaveIntent.NEW,
                )
            ],
        )
        ((_change, written),) = by_kind(view, ProjectItemKind.WORKFLOW)
        assert written.item_id != library.root.item_id
        copy = await content_module.process_items.open_workflow(written)
        assert (copy.name, copy.derivation_sources) == (name, (str(library.root),))


@pytest.mark.asyncio
async def test_a_copy_saved_again_continues_only_when_its_save_says_so(
    content_module: ContentModule,
) -> None:
    """Spec: review of E3 round 3 (3): a derivation saved again under its copy's ID continues
    that copy (ADR-0037 D7) only where the save says `continue`; saved as new, it is refused
    naming the copy, which keeps its version."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    copy_id = ItemId.generate()
    first = await _copy_named(content_module, library, "Read the street names")

    def deriving(content: WorkflowContent, intent: SaveIntent) -> DeriveItem:
        return DeriveItem(library.root, content, within=None, item_id=copy_id, intent=intent)

    view = await proposed(content_module, project, [deriving(first, SaveIntent.NEW)])
    again = first.model_copy(update={"description": "Read again."})

    async def commit(intent: SaveIntent) -> ChangeSetView:
        return await content_module.project_change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[deriving(again, intent)],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    with pytest.raises(DmwError) as refused:
        await commit(SaveIntent.NEW)
    assert refused.value.details["rule"] == "workflow_name_held"
    assert refused.value.details["name"] == "Read the street names"
    continued = await commit(SaveIntent.CONTINUE)
    ((_change, written),) = by_kind(continued, ProjectItemKind.WORKFLOW)
    assert written.item_id == copy_id
    assert (await content_module.process_items.open_workflow(written)).description == "Read again."


@pytest.mark.asyncio
async def test_a_workflow_copied_on_the_way_keeps_the_saves_intent(
    content_module: ContentModule,
) -> None:
    """Spec: review of E3 round 3 (3): deriving a library step within the library's root copies
    the root on the way; saved as new, that copy is refused where the project's own Workflow
    holds the root's name, so the project's Workflow is never replaced in place."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    own = await proposed(
        content_module,
        project,
        [CreateItem(sequence("Fictional root", {"key": "inner", "workflow": str(library.flow)}))],
    )
    held = VersionRef.parse(new_reference(own, ProjectItemKind.WORKFLOW, "Fictional root"))

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.commit_item_edits(
            own.record.change_set_id,
            expected_head=own.diff.head,
            edits=[
                DeriveItem(
                    source=library.step,
                    content=await changed_step(content_module, library.step),
                    within=library.root,
                    intent=SaveIntent.NEW,
                )
            ],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    assert refused.value.details["rule"] == "workflow_name_held"
    assert refused.value.details["workflow"] == str(held)
