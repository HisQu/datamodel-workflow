"""A project derives a library item (ADR-0037 D2, D7; FR-WF-7; PK-12): one derive edit names
the exact version changed and the Workflow version that runs it, and module B makes the
ordinary edits of one change set: the changed copy under a new ID that records its source,
a copy of each library Workflow on the way, a replacement of each of the project's own
Workflows there, and the bindings' `workflows` moved to the new root. Everything else keeps
its exact pins. The chain and the merge also run on a disposable MongoDB. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import BINDINGS_SCHEMA, ProjectBindings
from dmw.content.public.process import (
    ArtifactContent,
    StepContent,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
)
from dmw.content.public.project import CreateItem, DeriveItem, ProjectItemKind, ReplaceItem
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.checks import CheckStatus
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.test_project_libraries import ROLE, fictional_library
from tests.support import admit_any_pins, settings_with_local_configuration

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, ProjectEdit
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.refs import CollectionVersionRef

AUTHOR: Final = UserId.generate()
CHANGED: Final = "Mark the place names of one document with labels from the label list."


@pytest.fixture
def settings(tmp_path: Path, request: pytest.FixtureRequest) -> DmwSettings:
    """The content settings, with `content.maximum_edits_per_commit` set where a test asks."""
    repositories = (tmp_path / "repositories").as_posix()
    search_indexes = (tmp_path / "search-indexes").as_posix()
    limit = getattr(request, "param", None)
    return settings_with_local_configuration(
        tmp_path,
        f'[content]\nrepositories_root_directory = "{repositories}"\n'
        f'search_index_directory = "{search_indexes}"\n'
        "synchronise_writes_to_disk = false\n"
        + ("" if limit is None else f"maximum_edits_per_commit = {limit}\n"),
    )


async def _proposed(
    content: ContentModule, project: ProjectId, edits: list[ProjectEdit]
) -> ChangeSetView:
    return await content.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional change",
        edits=edits,
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )


async def _merged(
    content: ContentModule, project: ProjectId, edits: list[ProjectEdit]
) -> ChangeSetView:
    view = await _proposed(content, project, edits)
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )
    return view


def _sequence(name: str, *uses: dict[str, str]) -> WorkflowContent:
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


def _bindings(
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


class _Library:
    """A library whose root runs its annotation Workflow as a sub-workflow, so the step to
    change sits two library Workflows deep."""

    def __init__(self, project: ProjectId, step: str, flow: str, root: str) -> None:
        self.project = project
        self.step = VersionRef.parse(step)
        self.flow = VersionRef.parse(flow)
        self.root = VersionRef.parse(root)


async def _library(content: ContentModule) -> tuple[_Library, CollectionVersionRef]:
    library, _version, step, flow = await fictional_library(content)
    root_content = _sequence("Fictional root", {"key": "inner", "workflow": flow})
    view = await _merged(content, library, [CreateItem(root_content)])
    root = new_reference(view, ProjectItemKind.WORKFLOW, "Fictional root")
    return _Library(library, step, flow, root), await content.project_content.latest_version(
        library
    )


async def _project(
    content: ContentModule,
    library: _Library,
    version: CollectionVersionRef,
    *,
    runs: tuple[str, ...],
) -> ProjectId:
    project = ProjectId.generate()
    view = await _merged(content, project, [CreateItem(LABELS)])
    labels = new_reference(view, ProjectItemKind.LABEL_LIST, LABELS.name)
    await _merged(content, project, [CreateItem(_bindings(library.project, version, labels, runs))])
    return project


async def _changed_step(content: ContentModule, step: VersionRef) -> StepContent:
    stored = await content.process_items.open_step(step)
    return stored.model_copy(
        update={"definition": stored.definition.model_copy(update={"description": CHANGED})}
    )


def _by_kind(view: ChangeSetView, kind: ProjectItemKind) -> list[tuple[FileChangeKind, VersionRef]]:
    return [(item.change, item.new) for item in view.diff.items if item.kind is kind and item.new]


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
    library, version = await _library(content_module)
    project = await _project(content_module, library, version, runs=(str(library.root.item_id),))

    view = await _proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await _changed_step(content_module, library.step),
                within=library.root,
            )
        ],
    )

    assert view.check_run is not None
    assert view.check_run.status is CheckStatus.PASSED
    ((step_change, step),) = _by_kind(view, ProjectItemKind.STEP)
    workflows = {
        (await content_module.process_items.open_workflow(new)).name: (change, new)
        for change, new in _by_kind(view, ProjectItemKind.WORKFLOW)
    }
    ((bindings_change, bindings),) = _by_kind(view, ProjectItemKind.ARTIFACT)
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
async def test_a_project_workflow_on_the_way_is_replaced_and_the_bindings_stay(
    content_module: ContentModule,
) -> None:
    """Spec: map step 4, brief A2: the project's own Workflow that runs the library's is
    replaced in place, based on the version it had, and pins the copy; nothing else of the
    project changes, so its bindings stay."""
    library, version = await _library(content_module)
    project = await _project(content_module, library, version, runs=())
    own_content = _sequence("Own process", {"key": "annotation", "workflow": str(library.flow)})
    view = await _merged(content_module, project, [CreateItem(own_content)])
    own = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Own process"))

    view = await _proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await _changed_step(content_module, library.step),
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
    library, version = await _library(content_module)
    view = await _merged(
        content_module,
        library.project,
        [
            CreateItem(
                _sequence(
                    "Twice",
                    {"key": "direct", "step": str(library.step)},
                    {"key": "inner", "workflow": str(library.flow)},
                )
            )
        ],
    )
    twice = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Twice"))
    version = await content_module.project_content.latest_version(library.project)
    project = await _project(content_module, library, version, runs=(str(twice.item_id),))

    view = await _proposed(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await _changed_step(content_module, library.step),
                within=twice,
            )
        ],
    )

    ((_added, copy),) = _by_kind(view, ProjectItemKind.STEP)
    (root,) = [
        workflow
        for _change, new in _by_kind(view, ProjectItemKind.WORKFLOW)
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
async def test_a_historical_pin_is_copied_as_pinned_and_a_version_the_root_does_not_run_is_refused(
    content_module: ContentModule,
) -> None:
    """Spec: FR-WF-7, map "Library updates and historical pins": after the library changes its
    step, a root that still pins the older version derives exactly that version; naming the
    library's newer version, which the root doesn't run, is refused before anything is
    written."""
    library, version = await _library(content_module)
    newer = await _merged(
        content_module,
        library.project,
        [
            ReplaceItem(
                library.step.item_id,
                await _changed_step(content_module, library.step),
                based_on=library.step.version,
            )
        ],
    )
    (moved,) = (item.new for item in newer.diff.items if item.item_id == library.step.item_id)
    assert moved is not None
    version = await content_module.project_content.latest_version(library.project)
    project = await _project(content_module, library, version, runs=(str(library.root.item_id),))
    changed = await _changed_step(content_module, library.step)

    with pytest.raises(DmwError) as refused:
        await _proposed(
            content_module,
            project,
            [DeriveItem(source=moved, content=changed, within=library.root)],
        )
    view = await _proposed(
        content_module,
        project,
        [DeriveItem(source=library.step, content=changed, within=library.root)],
    )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["source"] == str(moved)
    ((_added, copy),) = _by_kind(view, ProjectItemKind.STEP)
    assert (await content_module.process_items.open_step(copy)).derived_from_steps == (
        library.step,
    )


@pytest.mark.asyncio
async def test_a_project_workflow_pinned_at_an_older_version_is_a_conflict(
    content_module: ContentModule,
) -> None:
    """Spec: D-8's `based_on`: a derivation within an older version of the project's own
    Workflow would overwrite what changed since, so it fails as a stale read."""
    library, version = await _library(content_module)
    project = await _project(content_module, library, version, runs=())
    first = _sequence("Own process", {"key": "annotation", "workflow": str(library.flow)})
    view = await _merged(content_module, project, [CreateItem(first)])
    own = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, "Own process"))
    await _merged(
        content_module,
        project,
        [
            ReplaceItem(
                own.item_id,
                first.model_copy(update={"description": "Runs the fictional annotation."}),
                based_on=own.version,
            )
        ],
    )

    with pytest.raises(DmwError) as refused:
        await _proposed(
            content_module,
            project,
            [
                DeriveItem(
                    source=library.step,
                    content=await _changed_step(content_module, library.step),
                    within=own,
                )
            ],
        )

    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT


@pytest.mark.asyncio
async def test_a_derivation_saved_again_is_refused_and_copies_nothing_twice(
    content_module: ContentModule,
) -> None:
    """Spec: brief acceptance "a repeated save": the same derive edit, with the copy's ID the
    form chose, committed again on the change set's new head is refused before any write, so
    no second chain of copies appears."""
    library, version = await _library(content_module)
    project = await _project(content_module, library, version, runs=(str(library.root.item_id),))
    edit = DeriveItem(
        source=library.step,
        content=await _changed_step(content_module, library.step),
        within=library.root,
        item_id=ItemId.generate(),
    )
    view = await _proposed(content_module, project, [edit])

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.commit_item_edits(
            view.record.change_set_id,
            expected_head=view.diff.head,
            edits=[edit],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details["item_id"] == str(edit.item_id)
    after = await content_module.project_change_sets.change_set_view(view.record.change_set_id)
    assert after.diff.head == view.diff.head


@pytest.mark.asyncio
@pytest.mark.parametrize("settings", [3], indirect=True)
async def test_a_derivation_larger_than_one_commit_may_be_is_refused_before_any_write(
    content_module: ContentModule,
) -> None:
    """Spec: brief item 1, `content.maximum_edits_per_commit`: the limit counts the edits a
    derivation expands to (here 3 copies and the bindings), and nothing is proposed."""
    library, version = await _library(content_module)
    project = await _project(content_module, library, version, runs=(str(library.root.item_id),))
    before = await content_module.project_change_sets.list_change_sets(
        project, state=None, limit=50
    )

    with pytest.raises(DmwError) as refused:
        await _proposed(
            content_module,
            project,
            [
                DeriveItem(
                    source=library.step,
                    content=await _changed_step(content_module, library.step),
                    within=library.root,
                )
            ],
        )

    assert refused.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
    after = await content_module.project_change_sets.list_change_sets(project, state=None, limit=50)
    assert len(after) == len(before)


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
    library, version = await _library(content_module)
    project = await _project(content_module, library, version, runs=(str(library.root.item_id),))
    view = await _merged(
        content_module,
        project,
        [
            DeriveItem(
                source=library.step,
                content=await _changed_step(content_module, library.step),
                within=library.root,
            )
        ],
    )
    ((_added, copy),) = _by_kind(view, ProjectItemKind.STEP)
    (root,) = [
        new
        for _change, new in _by_kind(view, ProjectItemKind.WORKFLOW)
        if (await content_module.process_items.open_workflow(new)).name == "Fictional root"
    ]
    await _merged(
        content_module,
        library.project,
        [
            ReplaceItem(
                library.step.item_id,
                await _changed_step(content_module, library.step),
                based_on=library.step.version,
            )
        ],
    )
    bumped = await content_module.project_content.latest_version(library.project)
    latest = await content_module.project_content.latest_version(project)
    stored = await content_module.project_libraries.bindings(latest)
    assert stored is not None
    artifact = await content_module.process_items.open_artifact(stored.reference)
    moved = stored.bindings.model_copy(update={"libraries": {str(library.project): str(bumped)}})
    await _merged(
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
