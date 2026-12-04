"""Definition checks in a project that pins a library (process-governance.md PG-5): a
draft's pinned references resolve as a run resolves them, in the project's own content
first, then in the library versions it pins. A disposable MongoDB holds the records;
fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.process.definition_values import PinnedItemSelector
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId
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
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import WorkflowContent

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


def _json(workflow: WorkflowContent) -> JsonValue:
    dumped: JsonValue = workflow.model_dump(mode="json", by_alias=True)
    return dumped


async def test_a_library_workflow_has_no_problems_in_a_project_that_pins_the_library(
    mongo_content: ContentModule,
) -> None:
    """The Workflow editor's check of a library Workflow, opened from a project that pins
    the library (the RG seed's case)."""
    library, version, _step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    unpinned = ProjectId.generate()
    await merged(mongo_content, unpinned, [CreateItem(LABELS)])
    reference = VersionRef.parse(flow)
    draft = _json(await mongo_content.process_items.open_workflow(reference))

    pinning = await mongo_content.process_items.validate_definition(
        project, reference.item_id, draft
    )
    elsewhere = await mongo_content.process_items.validate_definition(
        unpinned, reference.item_id, draft
    )

    assert pinning == []
    assert {problem.path for problem in elsewhere} == {
        f"content.steps.{index}.step" for index in range(3)
    }


async def test_a_project_workflow_may_pin_steps_of_the_library_it_pins(
    mongo_content: ContentModule,
) -> None:
    """Saving runs the same resolution: a project's own Workflow made of the library's
    steps saves, and flattens as a run reads it."""
    library, version, _step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    library_flow = await mongo_content.process_items.open_workflow(VersionRef.parse(flow))
    own = library_flow.model_copy(update={"name": "Annotate and model fictional places"})

    view = await merged(mongo_content, project, [CreateItem(own)])
    saved = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, own.name))
    flat = await mongo_content.process_items.flatten_workflow(
        saved, await mongo_content.project_content.latest_version(project)
    )

    assert [step.key for step in flat.steps] == ["annotate", "review", "propose"]
    with pytest.raises(DmwError) as raised:
        await merged(mongo_content, ProjectId.generate(), [CreateItem(own)])
    assert raised.value.code is ErrorCode.DEFINITION_INVALID


async def test_an_old_content_version_flattens_after_its_pin_is_removed(
    mongo_content: ContentModule,
) -> None:
    """Flattening resolves pins at the content version it is given, as selectors do: a
    later bindings edit that drops the library leaves the old version as it was."""
    library, version, step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    library_flow = await mongo_content.process_items.open_workflow(VersionRef.parse(flow))
    saved = await merged(mongo_content, project, [CreateItem(library_flow)])
    own = VersionRef.parse(new_reference(saved, ProjectItemKind.WORKFLOW, library_flow.name))
    bound = await mongo_content.project_content.latest_version(project)
    found = await mongo_content.project_libraries.bindings(bound)
    assert found is not None

    await merged(
        mongo_content,
        project,
        [
            ReplaceItem(
                item_id=found.reference.item_id, content=bindings_artifact(ModuleKind.PROJECT)
            )
        ],
    )
    latest = await mongo_content.project_content.latest_version(project)
    old = await mongo_content.process_items.flatten_workflow(own, bound)
    resolved = await mongo_content.process_items.resolve_item(
        bound, PinnedItemSelector(version=step), ProjectItemKind.STEP
    )

    assert old.steps[0].step == resolved == VersionRef.parse(step)
    with pytest.raises(DmwError) as unpinned:
        await mongo_content.process_items.flatten_workflow(own, latest)
    assert unpinned.value.code is ErrorCode.DEFINITION_INVALID


async def test_a_library_workflow_changes_in_the_library_not_from_a_pinning_project(
    mongo_content: ContentModule,
) -> None:
    """One process library, no copies (PG-5): a project's change set edits only the
    project's own items, so the library Workflow it pins is not replaced from there."""
    library, version, _step, flow = await fictional_library(mongo_content)
    project, _labels = await pinning_project(mongo_content, library, version)
    reference = VersionRef.parse(flow)
    library_flow = await mongo_content.process_items.open_workflow(reference)
    edited = library_flow.model_copy(update={"description": "Changed from a pinning project."})

    with pytest.raises(DmwError) as raised:
        await mongo_content.project_change_sets.propose_change_set(
            project_id=project,
            title="Edit the library Workflow",
            edits=[
                ReplaceItem(item_id=reference.item_id, content=edited, based_on=reference.version)
            ],
            actor=AUTHOR,
            admit_pins=admit_any_pins,
        )

    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert await mongo_content.project_content.latest_version(library) == version
