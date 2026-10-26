"""Definition checks in a project that pins a library (process-governance.md PG-5): a
draft's pinned references resolve as a run resolves them, in the project's own content
first, then in the library versions it pins. A disposable MongoDB holds the records;
fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content import build_content_module
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.data import build_check_engine
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef
from dmw.threads import ThreadsStepCatalogue
from tests.content.fictional_definitions import LABELS, new_reference
from tests.content.mongo_support import (
    PROCESSES_TEST_DATABASE_PREFIX,
    mongo_test_connection,
    mongo_test_settings,
)
from tests.content.process.test_project_libraries import (
    AUTHOR,
    fictional_library,
    merged,
    pinning_project,
)
from tests.content.support import FixedProjectCurators

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import WorkflowContent

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest_asyncio.fixture
async def content(tmp_path: Path) -> AsyncIterator[ContentModule]:
    settings = mongo_test_settings(tmp_path, database_prefix=PROCESSES_TEST_DATABASE_PREFIX)
    check_engine = build_check_engine(settings.data.checks)
    check_engine.start()
    try:
        async with mongo_test_connection(settings) as connection:
            yield build_content_module(
                settings.content,
                connection,
                check_engine=check_engine,
                step_catalogue=ThreadsStepCatalogue(),
                iri_base=settings.data.identifiers.iri_base,
                project_curators=FixedProjectCurators(),
            )
    finally:
        await check_engine.stop()


def _json(workflow: WorkflowContent) -> JsonValue:
    dumped: JsonValue = workflow.model_dump(mode="json", by_alias=True)
    return dumped


async def test_a_library_workflow_has_no_problems_in_a_project_that_pins_the_library(
    content: ContentModule,
) -> None:
    """The Workflow editor's check of a library Workflow, opened from a project that pins
    the library (the RG seed's case)."""
    library, version, _step, flow = await fictional_library(content)
    project, _labels = await pinning_project(content, library, version)
    unpinned = ProjectId.generate()
    await merged(content, unpinned, [CreateItem(LABELS)])
    reference = VersionRef.parse(flow)
    draft = _json(await content.process_items.open_workflow(reference))

    pinning = await content.process_items.validate_definition(project, reference.item_id, draft)
    elsewhere = await content.process_items.validate_definition(unpinned, reference.item_id, draft)

    assert pinning == []
    assert {problem.path for problem in elsewhere} == {
        f"content.steps.{index}.step" for index in range(3)
    }


async def test_a_project_workflow_may_pin_steps_of_the_library_it_pins(
    content: ContentModule,
) -> None:
    """Saving runs the same resolution: a project's own Workflow made of the library's
    steps saves, and flattens as a run reads it."""
    library, version, _step, flow = await fictional_library(content)
    project, _labels = await pinning_project(content, library, version)
    library_flow = await content.process_items.open_workflow(VersionRef.parse(flow))
    own = library_flow.model_copy(update={"name": "Annotate and model fictional places"})

    view = await merged(content, project, [CreateItem(own)])
    saved = VersionRef.parse(new_reference(view, ProjectItemKind.WORKFLOW, own.name))
    flat = await content.process_items.flatten_workflow(saved)

    assert [step.key for step in flat.steps] == ["annotate", "review", "propose"]
    with pytest.raises(DmwError) as raised:
        await merged(content, ProjectId.generate(), [CreateItem(own)])
    assert raised.value.code is ErrorCode.DEFINITION_INVALID


async def test_a_library_workflow_changes_in_the_library_not_from_a_pinning_project(
    content: ContentModule,
) -> None:
    """One process library, no copies (PG-5): a project's change set edits only the
    project's own items, so the library Workflow it pins is not replaced from there."""
    library, version, _step, flow = await fictional_library(content)
    project, _labels = await pinning_project(content, library, version)
    reference = VersionRef.parse(flow)
    library_flow = await content.process_items.open_workflow(reference)
    edited = library_flow.model_copy(update={"description": "Changed from a pinning project."})

    with pytest.raises(DmwError) as raised:
        await content.project_change_sets.propose_change_set(
            project_id=project,
            title="Edit the library Workflow",
            edits=[
                ReplaceItem(item_id=reference.item_id, content=edited, based_on=reference.version)
            ],
            actor=AUTHOR,
        )

    assert raised.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert await content.project_content.latest_version(library) == version
