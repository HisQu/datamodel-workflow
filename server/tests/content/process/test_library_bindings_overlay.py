"""Saving checks definitions against the bindings the commit leaves (process-governance.md
PG-5): the stored bindings artifact, overlaid with every edit of the same commit that
writes, rewrites, removes or adds one. A project keeps at most one. A disposable MongoDB
holds the records; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.project.bindings_edits import SECOND_BINDINGS
from dmw.content.public.project import CreateItem, ProjectItemKind, RemoveItem, ReplaceItem
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.process.test_project_libraries import (
    AUTHOR,
    bindings_artifact,
    fictional_library,
    merged,
    pinning_project,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.process.artifacts import ArtifactContent
    from dmw.content.project.edit_operations import ItemEdit
    from dmw.content.public.process import WorkflowContent
    from dmw.content.public.project import ChangeSetView
    from dmw.content.public.services import PinAdmission
    from dmw.kernel.refs import CollectionVersionRef

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

STEP_PATHS = {f"edits.1.content.steps.{index}.step" for index in range(3)}
"""The steps of the Workflow created by the second edit, each pinning a library step."""


async def _bindings_reference(content: ContentModule, project: ProjectId) -> VersionRef:
    found = await content.project_libraries.bindings(
        await content.project_content.latest_version(project)
    )
    assert found is not None
    return found.reference


async def _workflow(content: ContentModule, flow: str) -> WorkflowContent:
    return await content.process_items.open_workflow(VersionRef.parse(flow))


async def _refused(content: ContentModule, project: ProjectId, edits: list[ItemEdit]) -> DmwError:
    with pytest.raises(DmwError) as raised:
        await content.project_change_sets.propose_change_set(
            project_id=project,
            title="Fictional change",
            edits=edits,
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )
    assert raised.value.code is ErrorCode.DEFINITION_INVALID
    return raised.value


def _paths(error: DmwError) -> set[str]:
    problems = error.details["problems"]
    assert isinstance(problems, list)
    return {str(problem["path"]) for problem in problems if isinstance(problem, dict)}


@pytest.mark.parametrize("change", ["remove", "change_schema", "replace_pins"])
async def test_a_commit_that_drops_the_pin_cannot_use_the_library(
    mongo_content: ContentModule, change: str
) -> None:
    """The same commit removes the bindings, rewrites them as another artifact, or pins
    another library, and adds a Workflow of the old library's steps: refused, as the
    tree it leaves pins that library no more."""
    library, version, _step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    bindings = (await _bindings_reference(mongo_content, project)).item_id
    other, other_version, _other_step, _other_flow = await fictional_library(mongo_content)
    edits: dict[str, ItemEdit] = {
        "remove": RemoveItem(kind=ProjectItemKind.ARTIFACT, item_id=bindings),
        "change_schema": ReplaceItem(
            item_id=bindings,
            content=bindings_artifact(ModuleKind.PROJECT).model_copy(
                update={"schema_name": "fictional-other/1"}
            ),
        ),
        "replace_pins": ReplaceItem(
            item_id=bindings,
            content=bindings_artifact(
                ModuleKind.PROJECT, libraries={str(other): str(other_version)}
            ),
        ),
    }
    edit = edits[change]

    refused = await _refused(
        mongo_content, project, [edit, CreateItem(await _workflow(mongo_content, flow))]
    )

    assert _paths(refused) == STEP_PATHS


async def test_a_commit_that_replaces_the_pin_uses_the_new_library(
    mongo_content: ContentModule,
) -> None:
    """Pinning another library and switching the project's Workflow to its steps in one
    commit validates against the new pin."""
    library, version, _step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    saved = await merged(mongo_content, project, [CreateItem(await _workflow(mongo_content, flow))])
    own = VersionRef.parse(new_reference(saved, ProjectItemKind.WORKFLOW, "Annotate and model"))
    bindings = (await _bindings_reference(mongo_content, project)).item_id
    other, other_version, _other_step, other_flow = await fictional_library(mongo_content)

    await merged(
        mongo_content,
        project,
        [
            ReplaceItem(item_id=own.item_id, content=await _workflow(mongo_content, other_flow)),
            ReplaceItem(
                item_id=bindings,
                content=bindings_artifact(
                    ModuleKind.PROJECT, libraries={str(other): str(other_version)}
                ),
            ),
        ],
    )

    latest = await mongo_content.project_libraries.bindings(
        await mongo_content.project_content.latest_version(project)
    )
    assert latest is not None
    assert dict(latest.bindings.library_versions) == {other: other_version}


async def test_a_commit_may_remove_the_bindings_and_create_new_ones(
    mongo_content: ContentModule,
) -> None:
    """The stored bindings removed and new ones created with the same pin, in the commit
    that adds a Workflow of the library's steps: the tree it leaves pins the library."""
    library, version, _step, flow = await fictional_library(mongo_content)
    project, labels = await pinning_project(mongo_content, library, version)
    old = await _bindings_reference(mongo_content, project)
    created = bindings_artifact(
        ModuleKind.PROJECT,
        libraries={str(library): str(version)},
        roles={"label_list": labels.split("@")[0]},
    )

    await merged(
        mongo_content,
        project,
        [
            RemoveItem(kind=ProjectItemKind.ARTIFACT, item_id=old.item_id),
            CreateItem(await _workflow(mongo_content, flow)),
            CreateItem(created),
        ],
    )

    now = await _bindings_reference(mongo_content, project)
    assert now.item_id != old.item_id


async def test_a_commit_may_add_the_pin_after_the_workflow_that_uses_it(
    mongo_content: ContentModule,
) -> None:
    """A project without bindings adds a Workflow of library steps and, in a later edit
    of the same commit, the bindings that pin the library."""
    library, version, _step, flow = await fictional_library(mongo_content)
    project = ProjectId.generate()
    await merged(mongo_content, project, [CreateItem(LABELS)])

    await merged(
        mongo_content,
        project,
        [
            CreateItem(await _workflow(mongo_content, flow)),
            CreateItem(
                bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)})
            ),
        ],
    )

    latest = await mongo_content.project_libraries.bindings(
        await mongo_content.project_content.latest_version(project)
    )
    assert latest is not None
    assert dict(latest.bindings.library_versions) == {library: version}


async def test_a_project_keeps_at_most_one_bindings_artifact(
    mongo_content: ContentModule,
) -> None:
    """A second bindings artifact next to the stored one, or two in one commit, are
    refused at the edit that adds them."""
    library, version, _step, _flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    second = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)})

    beside_stored = await _refused(mongo_content, project, [CreateItem(second)])
    fresh = ProjectId.generate()
    await merged(mongo_content, fresh, [CreateItem(LABELS)])
    in_one_commit = await _refused(mongo_content, fresh, [CreateItem(second), CreateItem(second)])

    assert _paths(beside_stored) == {"edits.0.content"}
    assert _paths(in_one_commit) == {"edits.0.content", "edits.1.content"}


async def test_a_bindings_draft_is_checked_against_the_bindings_saving_it_leaves(
    mongo_content: ContentModule,
) -> None:
    """Checking a draft uses the same answer as saving it: a draft that would be a second
    bindings artifact is a problem, one that replaces the stored one is not."""
    library, version, _step, _flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    stored = (await _bindings_reference(mongo_content, project)).item_id
    draft = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)})
    body = draft.model_dump(mode="json", by_alias=True)

    second = await mongo_content.process_items.validate_definition(project, ItemId.generate(), body)
    replacing = await mongo_content.process_items.validate_definition(project, stored, body)

    assert [(problem.path, problem.message) for problem in second] == [("content", SECOND_BINDINGS)]
    assert replacing == []


async def test_planning_asks_about_pins_written_anew_on_the_base_it_writes(
    content_module: ContentModule,
) -> None:
    """Module A admits the pins that edits write anew or move to another version (JD-2).
    Planning asks it on the commit the edits are written on: `main` for a proposal, the
    change set's head for a commit. A pin the bindings keep is not asked about again, and
    a refusal writes nothing."""
    library, version, _step, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    bindings = (await _bindings_reference(content_module, project)).item_id
    await merged(content_module, library, [CreateItem(LABELS)])
    newer = await content_module.project_content.latest_version(library)
    asked: list[frozenset[ProjectId]] = []

    async def admit(libraries: frozenset[ProjectId]) -> None:
        asked.append(libraries)

    async def refuse(libraries: frozenset[ProjectId]) -> None:
        raise DmwError(ErrorCode.PERMISSION_DENIED, f"Not {sorted(map(str, libraries))}.")

    def pins(pinned: CollectionVersionRef) -> ArtifactContent:
        return bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(pinned)})

    async def propose(
        project_id: ProjectId, edit: ItemEdit, admit_pins: PinAdmission
    ) -> ChangeSetView:
        return await content_module.project_change_sets.propose_change_set(
            project_id=project_id,
            title="Fictional pins",
            edits=[edit],
            actor=AUTHOR,
            admit_pins=admit_pins,
        )

    await propose(project, ReplaceItem(bindings, pins(version)), refuse)
    with pytest.raises(DmwError) as refused:
        await propose(project, ReplaceItem(bindings, pins(newer)), refuse)
    bump = await propose(project, ReplaceItem(bindings, pins(newer)), admit)
    await propose(ProjectId.generate(), CreateItem(pins(version)), admit)
    await content_module.project_change_sets.commit_item_edits(
        bump.record.change_set_id,
        expected_head=bump.diff.head,
        edits=[ReplaceItem(bindings, pins(newer))],
        actor=AUTHOR,
        admit_pins=refuse,
    )

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert asked == [{library}, {library}]
