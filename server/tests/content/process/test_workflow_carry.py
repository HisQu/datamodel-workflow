"""Copies made while a Workflow is edited are carried through its tree (WD-1+3 D-8b, built
provisionally, awaiting acceptance). The editor's drawer saves a copy of a step the Workflow
runs; the Workflow's save sends its draft with the {source → copy} pairs. Module B moves every
placement of each source in the draft's tree to its copy, children first, as a derivation does:
a library Workflow on the way is copied once and records its source. Saved again, nothing is
copied twice. A pair whose copy the change set doesn't hold, or whose copy doesn't record its
source, is refused at that pair. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.workflows import placed_version
from dmw.content.public.process import StepUse, SubWorkflowUse, WorkflowContent
from dmw.content.public.project import (
    CarriedCopy,
    CarryCopies,
    CreateItem,
    DeriveItem,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.checks import CheckStatus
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
    merged,
    pinning_project,
    proposed,
    sequence,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ProjectEdit
    from dmw.kernel.ids import ProjectId


@pytest.mark.asyncio
async def test_a_copy_saved_in_the_drawer_takes_the_steps_direct_and_nested_placements(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b, the 4b witness: a Workflow runs a library step directly and again inside the
    library's annotation Workflow. The drawer copies the step, and the draft pins the copy where
    it runs the step directly. Saved with the pair, the nested placement moves too: the
    annotation Workflow is copied once, records its source and pins the same copy; its other
    steps keep their exact pins."""
    library, project, twice = await _project_running_twice(content_module)
    view, copy = await _copied(content_module, project, None, library.step)

    view = await _committed(
        content_module, view, [_carry(twice, _twice(copy, library.flow), (library.step, copy))]
    )

    assert view.check_run is not None
    assert view.check_run.status is CheckStatus.PASSED
    assert by_kind(view, ProjectItemKind.STEP) == [(FileChangeKind.ADDED, copy)]
    direct, inner = await _placements(content_module, view, twice)
    assert direct == str(copy)
    assert {new.item_id: change for change, new in by_kind(view, ProjectItemKind.WORKFLOW)} == {
        twice.item_id: FileChangeKind.MODIFIED,
        inner.item_id: FileChangeKind.ADDED,
    }
    flow = await content_module.process_items.open_workflow(inner)
    original = await content_module.process_items.open_workflow(library.flow)
    assert flow.derived_from_workflows == (library.flow,)
    assert _steps(flow) == [str(copy), *_steps(original)[1:]]


@pytest.mark.asyncio
async def test_two_copies_saved_with_one_workflow_share_one_copy_of_the_workflow_on_the_way(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b: the drawer copies two steps of the annotation Workflow, one of which the
    Workflow also runs directly. One save carries both pairs: one copy of the annotation
    Workflow pins both step copies."""
    library, project, twice = await _project_running_twice(content_module)
    original = await content_module.process_items.open_workflow(library.flow)
    review = VersionRef.parse(_steps(original)[1])
    view, step_copy = await _copied(content_module, project, None, library.step)
    view, review_copy = await _copied(content_module, project, view, review)

    view = await _committed(
        content_module,
        view,
        [
            _carry(
                twice,
                _twice(step_copy, library.flow),
                (library.step, step_copy),
                (review, review_copy),
            )
        ],
    )

    _direct, inner = await _placements(content_module, view, twice)
    flow = await content_module.process_items.open_workflow(inner)
    assert _steps(flow) == [str(step_copy), str(review_copy), _steps(original)[2]]
    assert len(by_kind(view, ProjectItemKind.WORKFLOW)) == 2


@pytest.mark.asyncio
async def test_saved_again_the_workflow_continues_its_copies_and_copies_nothing_twice(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b, "a second save copies nothing twice": the drawer saves the step's copy again,
    and the Workflow's draft, which still runs the library's annotation Workflow, is saved again
    with the pair's new version. The annotation Workflow's copy from the first save gets its
    next version, pinning the copy's new version; no item is made twice."""
    library, project, twice = await _project_running_twice(content_module)
    view, copy = await _copied(content_module, project, None, library.step)
    view = await _committed(
        content_module, view, [_carry(twice, _twice(copy, library.flow), (library.step, copy))]
    )
    made = {item.item_id for item in view.diff.items}
    _direct, first_inner = await _placements(content_module, view, twice)
    saved = _version(view, twice.item_id)
    stored = await content_module.process_items.open_step(copy)
    renamed = stored.model_copy(
        update={"definition": stored.definition.model_copy(update={"name": "Annotate places"})}
    )
    view = await _committed(
        content_module, view, [ReplaceItem(copy.item_id, renamed, based_on=copy.version)]
    )
    again = _version(view, copy.item_id)

    view = await _committed(
        content_module,
        view,
        [_carry(saved, _twice(again, library.flow), (library.step, again))],
    )

    assert {item.item_id for item in view.diff.items} == made
    direct, inner = await _placements(content_module, view, twice)
    assert direct == str(again)
    assert inner.item_id == first_inner.item_id
    flow = await content_module.process_items.open_workflow(inner)
    assert (_steps(flow)[0], flow.derived_from_workflows) == (str(again), (library.flow,))


@pytest.mark.asyncio
async def test_a_fork_the_project_made_itself_keeps_its_own_content_and_place(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b, Sol 4b r2 S2, as WN-1 changes it (the orchestrator, 4 Nov 08:13): a Workflow
    runs the library's step, the library's annotation Workflow, and the project's own fork of
    that Workflow, which records it as its source and holds its name. WN-1: within one content
    tree at most one current Workflow holds a name; Johannes, 4 Nov 06:51: "it needs to update
    workflows versions and have them be versioned items that can be derived from the older one,
    we need to keep it clean and simple". So the carry can't give the library Workflow's
    placement a second copy under the fork's name: the commit is refused, naming the fork
    (WN-3b), and the fork keeps its own content and place, never taken for that copy."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    original = await content_module.process_items.open_workflow(library.flow)
    forked = original.model_copy(update={"description": "Annotates, models, then checks again."})
    fork_id = ItemId.generate()
    view = await merged(
        content_module,
        project,
        [DeriveItem(source=library.flow, content=forked, within=None, item_id=fork_id)],
    )
    fork = _version(view, fork_id)
    view = await merged(
        content_module, project, [CreateItem(_three(library.step, library.flow, fork))]
    )
    three = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Three ways"))
    view, copy = await _copied(content_module, project, None, library.step)

    with pytest.raises(DmwError) as refused:
        await _committed(
            content_module,
            view,
            [_carry(three, _three(copy, library.flow, fork), (library.step, copy))],
        )

    _assert_refused_naming_the_fork(refused.value, original.name)
    await _assert_nothing_written(content_module, view)
    own = await content_module.process_items.open_workflow(fork)
    assert own.description == forked.description


@pytest.mark.asyncio
async def test_a_placement_the_person_changed_is_not_taken_back_and_its_copy_continues(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b, Sol 4b r3 S2 and r4 S4, as WN-1 changes it (the orchestrator, 4 Nov 08:13):
    the Workflow runs the project's fork of the library's annotation Workflow, which holds its
    name; in the editor the person replaces the fork with the library Workflow itself, under the
    same key, and saves with the drawer's copy of the library step. WN-1: within one content tree
    at most one current Workflow holds a name; Johannes, 4 Nov 06:51: "it needs to update
    workflows versions and have them be versioned items that can be derived from the older one,
    we need to keep it clean and simple". So the placement can't get a second copy under the
    fork's name: the commit is refused, naming the fork (WN-3b), and the fork is neither put
    back nor changed: nothing is left to take back."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(content_module, library, version, runs=())
    original = await content_module.process_items.open_workflow(library.flow)
    forked = original.model_copy(update={"description": "Annotates, models, then checks again."})
    fork_id = ItemId.generate()
    view = await merged(
        content_module,
        project,
        [DeriveItem(source=library.flow, content=forked, within=None, item_id=fork_id)],
    )
    fork = _version(view, fork_id)
    opened_draft = _twice(library.step, fork)
    view = await merged(content_module, project, [CreateItem(opened_draft)])
    opened = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Twice"))
    view, copy = await _copied(content_module, project, None, library.step)
    first_draft = _twice(copy, library.flow)

    with pytest.raises(DmwError) as refused:
        await _committed(
            content_module,
            view,
            [_carry(opened, first_draft, (library.step, copy), submitted=opened_draft)],
        )

    _assert_refused_naming_the_fork(refused.value, original.name)
    await _assert_nothing_written(content_module, view)
    assert (await content_module.process_items.open_workflow(fork)).description == (
        forked.description
    )


def _assert_refused_naming_the_fork(error: DmwError, name: str) -> None:
    """The WN-3b problem at the carried Workflow's edit, naming the fork that holds the name."""
    assert error.code is ErrorCode.DEFINITION_INVALID
    assert error.details["problems"] == [
        {
            "path": "edits.0.content.name",
            "message": f"A Workflow named “{name}” exists: edit it, or choose another name.",
        }
    ]


async def _assert_nothing_written(content: ContentModule, view: ChangeSetView) -> None:
    after = await content.project_change_sets.change_set_view(view.record.change_set_id)
    assert after.diff.head == view.diff.head


@pytest.mark.asyncio
async def test_a_pair_whose_copy_the_change_set_does_not_hold_is_refused_at_that_pair(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b: a pair is taken only if the change set holds its copy at that version. Here
    the drawer's copy went into another change set."""
    library, project, twice = await _project_running_twice(content_module)
    _elsewhere, copy = await _copied(content_module, project, None, library.step)

    with pytest.raises(DmwError) as refused:
        await proposed(
            content_module,
            project,
            [_carry(twice, _twice(copy, library.flow), (library.step, copy))],
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == "edits.0.carry.0.copy"


@pytest.mark.asyncio
async def test_a_pair_whose_copy_does_not_record_that_source_is_refused_at_that_pair(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b: a pair is taken only if its copy records exactly that source. Here the pair
    names the annotation Workflow as the source of the step's copy."""
    library, project, twice = await _project_running_twice(content_module)
    view, copy = await _copied(content_module, project, None, library.step)

    with pytest.raises(DmwError) as refused:
        await _committed(
            content_module,
            view,
            [_carry(twice, _twice(copy, library.flow), (library.flow, copy))],
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["field"] == "edits.0.carry.0.source"


@pytest.mark.asyncio
async def test_a_library_workflow_derived_in_the_editor_saves_its_carried_draft(
    content_module: ContentModule,
) -> None:
    """Spec: D-8b with PK-12: the editor opened the library's root, which the project runs. The
    drawer copies the library's step; the root's save is a derivation of the root with the pair.
    The carry runs first, so the draft runs a copy of the annotation Workflow that pins the step
    copy; the derivation then saves that draft as the root's copy, which records the root and
    which the bindings run. Each Workflow is copied once."""
    library, version = await library_with_root(content_module)
    project = await pinning_project(
        content_module, library, version, runs=(str(library.root.item_id),)
    )
    view, copy = await _copied(content_module, project, None, library.step)
    root = await content_module.process_items.open_workflow(library.root)
    draft = root.model_copy(update={"description": "Runs the annotation on every document."})
    root_id = ItemId.generate()

    view = await _committed(
        content_module,
        view,
        [
            CarryCopies(
                edit=DeriveItem(
                    source=library.root, content=draft, within=library.root, item_id=root_id
                ),
                copies=(CarriedCopy(library.step, copy),),
                submitted=_submitted(root),
            )
        ],
    )

    saved = await content_module.process_items.open_workflow(_version(view, root_id))
    assert (saved.description, saved.derived_from_workflows) == (
        draft.description,
        (library.root,),
    )
    (inner,) = saved.steps
    assert isinstance(inner, SubWorkflowUse)
    flow = await content_module.process_items.open_workflow(VersionRef.parse(inner.workflow))
    assert (_steps(flow)[0], flow.derived_from_workflows) == (str(copy), (library.flow,))
    assert [change for change, _new in by_kind(view, ProjectItemKind.WORKFLOW)] == [
        FileChangeKind.ADDED,
        FileChangeKind.ADDED,
    ]
    ((_change, bindings),) = by_kind(view, ProjectItemKind.ARTIFACT)
    stored = await content_module.process_items.open_artifact(bindings)
    assert isinstance(stored.content, dict)
    assert stored.content["workflows"] == [str(root_id)]


async def _project_running_twice(
    content: ContentModule,
) -> tuple[Library, ProjectId, VersionRef]:
    """A project pinning the library, whose own Workflow runs the library's step directly and
    again inside the library's annotation Workflow."""
    library, version = await library_with_root(content)
    project = await pinning_project(content, library, version, runs=())
    view = await merged(content, project, [CreateItem(_twice(library.step, library.flow))])
    return (
        library,
        project,
        VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Twice")),
    )


def _twice(step: VersionRef, flow: VersionRef) -> WorkflowContent:
    return sequence(
        "Twice", {"key": "direct", "step": str(step)}, {"key": "inner", "workflow": str(flow)}
    )


def _three(step: VersionRef, flow: VersionRef, fork: VersionRef) -> WorkflowContent:
    return sequence(
        "Three ways",
        {"key": "direct", "step": str(step)},
        {"key": "inner", "workflow": str(flow)},
        {"key": "fork", "workflow": str(fork)},
    )


def _carry(
    workflow: VersionRef,
    draft: WorkflowContent,
    *pairs: tuple[VersionRef, VersionRef],
    submitted: WorkflowContent | None = None,
) -> CarryCopies:
    """The Workflow's save: its draft, based on the version it has, with the drawer's pairs; the
    editor last saved or opened `submitted`, by default the draft itself (every placement kept)."""
    return CarryCopies(
        edit=ReplaceItem(workflow.item_id, draft, based_on=workflow.version),
        copies=tuple(CarriedCopy(source, copy) for source, copy in pairs),
        submitted=_submitted(submitted or draft),
    )


def _submitted(workflow: WorkflowContent) -> dict[str, VersionRef]:
    """A draft's placements by key, as the editor sends what it last submitted."""
    return {
        use.key: VersionRef.parse(placed)
        for use in workflow.steps
        if (placed := placed_version(use)) is not None
    }


async def _copied(
    content: ContentModule, project: ProjectId, into: ChangeSetView | None, source: VersionRef
) -> tuple[ChangeSetView, VersionRef]:
    """The drawer's save: a changed copy of `source` that no Workflow runs yet, in a new change
    set or `into`."""
    copy_id = ItemId.generate()
    edits: list[ProjectEdit] = [
        DeriveItem(
            source=source,
            content=await changed_step(content, source),
            within=None,
            item_id=copy_id,
        )
    ]
    view = await (
        proposed(content, project, edits) if into is None else _committed(content, into, edits)
    )
    return view, _version(view, copy_id)


async def _committed(
    content: ContentModule, view: ChangeSetView, edits: list[ProjectEdit]
) -> ChangeSetView:
    return await content.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


async def _placements(
    content: ContentModule, view: ChangeSetView, twice: VersionRef
) -> tuple[str, VersionRef]:
    """The step the saved Workflow runs directly, and the annotation Workflow it runs."""
    saved = await content.process_items.open_workflow(_version(view, twice.item_id))
    direct, inner = saved.steps
    assert isinstance(direct, StepUse)
    assert isinstance(inner, SubWorkflowUse)
    return direct.step, VersionRef.parse(inner.workflow)


def _steps(workflow: WorkflowContent) -> list[str]:
    return [use.step for use in workflow.steps if isinstance(use, StepUse)]


def _version(view: ChangeSetView, item_id: ItemId) -> VersionRef:
    (version,) = (item.new for item in view.diff.items if item.item_id == item_id)
    assert version is not None
    return version
