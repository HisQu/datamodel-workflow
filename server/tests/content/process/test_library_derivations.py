"""A project derives a library item (ADR-0037 D2, D7; FR-WF-7; PK-12): one derive edit names
the exact version changed and the Workflow version that runs it, and module B makes the
ordinary edits of one change set: the changed copy under a new ID that records its source,
a copy of each library Workflow on the way, a replacement of each of the project's own
Workflows there, and the bindings' `workflows` moved to the new root. Everything else keeps
its exact pins. What is refused before any write is in `test_library_derivation_refusals.py`.
The chain and the merge also run on a disposable MongoDB. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import StepContent, StepUse, SubWorkflowUse
from dmw.content.public.project import CreateItem, DeriveItem, ProjectItemKind, ReplaceItem
from dmw.content.public.reviews import UnitChange, UnitKind
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.checks import CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.library_derivation_support import (
    AUTHOR,
    CHANGED,
    by_kind,
    changed_step,
    library_with_root,
    merged,
    newer_library_step,
    pinning_project,
    proposed,
    sequence,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

ASK_FOR_THE_CHANGE: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Ask for the change",
            "description": "A person says which process step to change and how.",
            "instructions": "Name the step and the change.",
            "inputs": {},
            "response": {"kind": "text"},
        },
    }
)
"""The authoring Workflow's own step: it runs none of the library's (VF0-J2-02)."""


@pytest.mark.asyncio
async def test_deriving_a_step_within_a_library_root_copies_each_library_workflow_on_the_way(
    content_module: ContentModule,
) -> None:
    await _derives_the_chain(content_module)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_the_chain_is_derived_on_mongodb(
    mongo_content: ContentModule,
) -> None:
    await _derives_the_chain(mongo_content)


async def _derives_the_chain(content_module: ContentModule) -> None:
    """Spec: ADR-0037 D2/D7, FR-WF-7, brief item 1: S → library W → library R becomes a new
    S2, W2 and R2 that each record their exact source, W2 pins S2 and R2 pins W2, the
    unchanged steps keep their exact pins, and the bindings run R2 where they ran R."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )

    view = await proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=library.root,
            )
        ],
    )

    assert view.check_run is not None
    assert view.check_run.status is CheckStatus.PASSED
    ((step_change, step),) = by_kind(view, ProjectItemKind.STEP)
    workflows = {
        (await content_module.process_items.open_workflow(new)).name: (change, new)
        for change, new in by_kind(view, ProjectItemKind.WORKFLOW)
    }
    ((bindings_change, bindings),) = by_kind(view, ProjectItemKind.ARTIFACT)
    assert step_change is FileChangeKind.ADDED
    assert {name: change for name, (change, _new) in workflows.items()} == {
        "Annotate and model": FileChangeKind.ADDED,
        "Fictional root": FileChangeKind.ADDED,
    }
    assert bindings_change is FileChangeKind.MODIFIED
    copy = await content_module.process_items.open_step(step)
    flow = await content_module.process_items.open_workflow(workflows["Annotate and model"][1])
    root = await content_module.process_items.open_workflow(workflows["Fictional root"][1])
    original = await content_module.process_items.open_workflow(library.flow)
    assert copy.definition.description == CHANGED
    assert copy.derived_from_steps == (library.step,)
    assert flow.derived_from_workflows == (library.flow,)
    assert root.derived_from_workflows == (library.root,)
    assert [use.step for use in flow.steps if isinstance(use, StepUse)] == [
        str(step),
        *(use.step for use in original.steps[1:] if isinstance(use, StepUse)),
    ]
    assert [use.workflow for use in root.steps if isinstance(use, SubWorkflowUse)] == [
        str(workflows["Annotate and model"][1])
    ]
    stored = await content_module.process_items.open_artifact(bindings)
    assert isinstance(stored.content, dict)
    assert stored.content["workflows"] == [str(root_id := workflows["Fictional root"][1].item_id)]
    assert stored.content["libraries"] == {str(library.project): str(version)}
    assert root_id != library.root.item_id


@pytest.mark.asyncio
async def test_a_library_copy_reads_as_a_change_of_the_library_item_it_derives_from(
    content_module: ContentModule,
) -> None:
    """Spec: IM-THREAD ("what changes in readable terms"), found on 25 Nov: an edit Run's
    review listed an edited library process schema as "new". Each copy a derivation makes is
    a new file of the project (D7), and the review says it changes the library item: the diff
    names that library version and compares the copy with it, so only the edited field shows,
    and the copy's review unit is a change, not an addition."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )

    view = await proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=library.root,
            )
        ],
    )

    copies = {
        item.item_id: item
        for item in view.diff.items
        if item.kind in {ProjectItemKind.STEP, ProjectItemKind.WORKFLOW}
    }
    assert {str(item.library_source) for item in copies.values()} == {
        str(library.step),
        str(library.flow),
        str(library.root),
    }
    (step,) = (item for item in copies.values() if item.kind is ProjectItemKind.STEP)
    assert step.change is FileChangeKind.ADDED
    assert getattr(step.content, "changed_fields", None) == ("description",)
    state = await content_module.review_marks.review_state(view.record.change_set_id)
    unit_changes = {
        unit.items[0].item_id: unit.change
        for unit in state.units
        if unit.kind is UnitKind.ITEM and unit.items and unit.items[0].item_id in copies
    }
    assert unit_changes == dict.fromkeys(copies, UnitChange.CHANGED)


@pytest.mark.asyncio
async def test_a_project_workflow_on_the_way_is_replaced_and_the_bindings_stay(
    content_module: ContentModule,
) -> None:
    """Spec: map step 4, brief A2: the project's own Workflow that runs the library's is
    replaced in place, based on the version it had, and pins the copy; nothing else of the
    project changes, so its bindings stay."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    own_content = sequence("Own process", {"key": "annotation", "workflow": str(library.flow)})
    view = await merged(content_module, project, [CreateItem(own_content)])
    own = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Own process"))

    view = await proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=own,
            )
        ],
    )

    changes = sorted((item.kind.value, item.change.value) for item in view.diff.items)
    assert changes == [("step", "added"), ("workflow", "added"), ("workflow", "modified")]
    (replaced,) = (item for item in view.diff.items if item.change is FileChangeKind.MODIFIED)
    assert replaced.item_id == own.item_id
    assert replaced.old == own
    assert replaced.new is not None
    own_after = await content_module.process_items.open_workflow(replaced.new)
    assert own_after.derived_from is None


@pytest.mark.asyncio
async def test_every_placement_of_the_source_in_the_root_gets_the_one_copy(
    content_module: ContentModule,
) -> None:
    """Spec: PK12-J1: within the chosen root, every placement of that exact step version gets
    S2: the root's own use and the use inside its sub-workflow pin the same copy."""
    library, version = await library_with_root(content_module)
    view = await merged(
        content_module,
        library.project,
        [
            CreateItem(
                sequence(
                    "Twice",
                    {"key": "direct", "step": str(library.step)},
                    {"key": "inner", "workflow": str(library.flow)},
                )
            )
        ],
    )
    twice = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Twice"))
    version = await content_module.project_content.latest_version(library.project)
    project = await pinning_project(content_module, library, version, runs=(str(twice.item_id),))

    view = await proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=twice,
            )
        ],
    )

    ((_added, copy),) = by_kind(view, ProjectItemKind.STEP)
    (root,) = [
        workflow
        for _change, new in by_kind(view, ProjectItemKind.WORKFLOW)
        if (workflow := await content_module.process_items.open_workflow(new)).name == "Twice"
    ]
    direct, inner = root.steps
    assert isinstance(direct, StepUse)
    assert isinstance(inner, SubWorkflowUse)
    flow = await content_module.process_items.open_workflow(VersionRef.parse(inner.workflow))
    first = flow.steps[0]
    assert isinstance(first, StepUse)
    assert (direct.step, first.step) == (str(copy), str(copy))
    assert flow.derived_from_workflows == (library.flow,)


@pytest.mark.asyncio
async def test_a_historical_pin_is_copied_as_pinned(content_module: ContentModule) -> None:
    """Spec: FR-WF-7, map "Library updates and historical pins": after the library changes its
    step, a root that still pins the older version derives exactly that version."""
    library, version = await library_with_root(content_module)
    await newer_library_step(content_module, library)
    version = await content_module.project_content.latest_version(library.project)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    changed = await changed_step(content_module, library.step)

    view = await proposed(
        content_module,
        project,
        [DeriveItem(source=library.step, content=changed, within=library.root)],
    )

    ((_added, copy),) = by_kind(view, ProjectItemKind.STEP)
    assert (await content_module.process_items.open_step(copy)).derived_from_steps == (
        library.step,
    )


@pytest.mark.asyncio
async def test_a_derivation_saved_again_continues_its_copies_and_copies_nothing_twice(
    content_module: ContentModule,
) -> None:
    """Spec: brief acceptance "a repeated save" (Sol R3-1): the same derive edit, with the copy's
    ID the form chose, saved again into the change set gives the copy its next version and
    replaces each copy on the way to pin it, so the root runs the latest copy and no item is
    made twice; the bindings already run the root's copy."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    first = await changed_step(content_module, library.step)
    copy_id = ItemId.generate()
    view = await proposed(
        content_module,
        project,
        [DeriveItem(source=library.step, content=first, within=library.root, item_id=copy_id)],
    )
    made = {item.item_id for item in view.diff.items}
    again = first.model_copy(
        update={"definition": first.definition.model_copy(update={"name": "Annotate places"})}
    )

    view = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[
            DeriveItem(source=library.step, content=again, within=library.root, item_id=copy_id)
        ],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    assert {item.item_id for item in view.diff.items} == made
    ((_added, copy),) = by_kind(view, ProjectItemKind.STEP)
    assert copy.item_id == copy_id
    saved = await content_module.process_items.open_step(copy)
    assert (saved.name, saved.derived_from_steps) == ("Annotate places", (library.step,))
    (root,) = [
        new
        for _change, new in by_kind(view, ProjectItemKind.WORKFLOW)
        if (await content_module.process_items.open_workflow(new)).name == "Fictional root"
    ]
    (inner,) = (await content_module.process_items.open_workflow(root)).steps
    assert isinstance(inner, SubWorkflowUse)
    flow = await content_module.process_items.open_workflow(VersionRef.parse(inner.workflow))
    assert isinstance(flow.steps[0], StepUse)
    assert flow.steps[0].step == str(copy)


@pytest.mark.asyncio
async def test_saved_again_the_projects_own_workflow_moves_on_from_the_version_it_has_now(
    content_module: ContentModule,
) -> None:
    """Spec: Sol R3-1, map step 4: the project's own Workflow that the first save replaced is
    replaced again on the version it has now, not refused as stale."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    own_content = sequence("Own process", {"key": "annotation", "workflow": str(library.flow)})
    view = await merged(content_module, project, [CreateItem(own_content)])
    own = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Own process"))
    first = await changed_step(content_module, library.step)
    copy_id = ItemId.generate()
    view = await proposed(
        content_module,
        project,
        [DeriveItem(source=library.step, content=first, within=own, item_id=copy_id)],
    )
    again = first.model_copy(
        update={"definition": first.definition.model_copy(update={"name": "Annotate places"})}
    )

    view = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[DeriveItem(source=library.step, content=again, within=own, item_id=copy_id)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )

    ((_added, copy),) = by_kind(view, ProjectItemKind.STEP)
    (own_now,) = (item.new for item in view.diff.items if item.item_id == own.item_id)
    assert own_now is not None
    (annotation,) = (await content_module.process_items.open_workflow(own_now)).steps
    assert isinstance(annotation, SubWorkflowUse)
    flow = await content_module.process_items.open_workflow(VersionRef.parse(annotation.workflow))
    assert isinstance(flow.steps[0], StepUse)
    assert flow.steps[0].step == str(copy)


@pytest.mark.asyncio
async def test_a_step_is_derived_within_the_workflow_the_request_is_about_and_merges(
    content_module: ContentModule,
) -> None:
    """Spec: PK12-J1 as corrected (VF0-J2-02): asked through an authoring Workflow to change the
    review step of the modelling Workflow, the derivation names the modelling Workflow. The
    authoring Workflow, which doesn't run the step, is refused as the root (D3.2); within the
    modelling Workflow it is proposed, merged, and the project then runs the copy."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    view = await merged(content_module, project, [CreateItem(ASK_FOR_THE_CHANGE)])
    own_step = new_reference(view, ProjectItemKind.STEP, ASK_FOR_THE_CHANGE.name)
    authoring_content = sequence("Improve this process", {"key": "ask", "step": own_step})
    view = await merged(content_module, project, [CreateItem(authoring_content)])
    authoring = VersionRef.parse(
        new_reference(view, ProjectItemKind.WORKFLOW, "Improve this process")
    )
    review = (await content_module.process_items.open_workflow(library.flow)).steps[1]
    assert isinstance(review, StepUse)
    source = VersionRef.parse(review.step)
    changed = await changed_step(content_module, source)

    with pytest.raises(DmwError) as refused:
        await proposed(
            content_module, project, [DeriveItem(source=source, content=changed, within=authoring)]
        )
    view = await merged(
        content_module,
        project,
        [DeriveItem(source=source, content=changed, within=library.root)],
    )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["within"] == str(authoring)
    ((_added, copy),) = by_kind(view, ProjectItemKind.STEP)
    (root,) = [
        new
        for _change, new in by_kind(view, ProjectItemKind.WORKFLOW)
        if (await content_module.process_items.open_workflow(new)).name == "Fictional root"
    ]
    (inner,) = (await content_module.process_items.open_workflow(root)).steps
    assert isinstance(inner, SubWorkflowUse)
    flow = await content_module.process_items.open_workflow(VersionRef.parse(inner.workflow))
    review_now = flow.steps[1]
    assert isinstance(review_now, StepUse)
    assert review_now.step == str(copy)


@pytest.mark.asyncio
async def test_after_the_merge_the_project_runs_its_root_and_a_library_bump_keeps_it(
    content_module: ContentModule,
) -> None:
    await _merged_derivation_survives_a_bump(content_module)


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_merged_derivation_survives_a_bump_on_mongodb(
    mongo_content: ContentModule,
) -> None:
    await _merged_derivation_survives_a_bump(mongo_content)


async def _merged_derivation_survives_a_bump(content_module: ContentModule) -> None:
    """Spec: ADR-0037 D2/D3, FR-WF-7: once merged, the project's listing runs R2 and no longer
    marks R, and R2 flattens to S2 with every other exact pin. A later library version that
    the project pins keeps R2, its pins and its ancestry as they are."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    view = await merged(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await changed_step(content_module, library.step),
                within=library.root,
            )
        ],
    )
    ((_added, copy),) = by_kind(view, ProjectItemKind.STEP)
    (root,) = [
        new
        for _change, new in by_kind(view, ProjectItemKind.WORKFLOW)
        if (await content_module.process_items.open_workflow(new)).name == "Fictional root"
    ]
    await newer_library_step(content_module, library)
    bumped = await content_module.project_content.latest_version(library.project)
    latest = await content_module.project_content.latest_version(project)
    stored = await content_module.project_libraries.bindings(latest)
    assert stored is not None
    artifact = await content_module.process_items.open_artifact(stored.reference)
    moved = stored.bindings.model_copy(update={"libraries": {str(library.project): str(bumped)}})
    await merged(
        content_module,
        project,
        [
            ReplaceItem(
                stored.reference.item_id,
                artifact.model_copy(update={"content": moved.model_dump(mode="json")}),
                based_on=stored.reference.version,
            )
        ],
    )

    latest = await content_module.project_content.latest_version(project)
    listing = await content_module.process_contracts.list_workflows(latest, text_filter=None)
    runs = {str(entry.reference): entry.runs_in_project for entry in listing.workflows}
    assert runs[str(root)] is True
    assert not any(
        runs_here
        for reference, runs_here in runs.items()
        if VersionRef.parse(reference).item_id == library.root.item_id
    )
    derived_root = await content_module.process_items.open_workflow(root)
    (inner,) = derived_root.steps
    assert isinstance(inner, SubWorkflowUse)
    flow = await content_module.process_items.open_workflow(VersionRef.parse(inner.workflow))
    first = flow.steps[0]
    assert isinstance(first, StepUse)
    assert first.step == str(copy)
    assert derived_root.derived_from_workflows == (library.root,)
    assert (await content_module.process_items.open_step(copy)).derived_from_steps == (
        library.step,
    )
