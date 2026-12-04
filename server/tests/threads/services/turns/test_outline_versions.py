"""A Thread's outline resolves its Workflow's pins at the content version the Thread is
bound to, as its selectors do (process-governance.md PG-5): removing a library pin from
the project later changes nothing for a Thread bound before, whether its outline is
cached or read anew. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.project import CreateItem, ProjectItemKind, ReplaceItem
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import VersionRef
from dmw.threads.services.turns.outlines import OutlineReader
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import (
    bindings_artifact,
    fictional_library,
    merged,
)

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_an_old_thread_keeps_its_outline_after_the_pin_is_removed(world: World) -> None:
    content = world.content
    library, version, _step, flow = await fictional_library(content)
    pinned = bindings_artifact(ModuleKind.PROJECT, libraries={str(library): str(version)})
    pinning = await merged(content, world.project_id, [CreateItem(pinned)])
    bindings = VersionRef.parse(new_reference(pinning, ProjectItemKind.ARTIFACT, pinned.name))
    library_flow = await content.process_items.open_workflow(VersionRef.parse(flow))
    saved = await merged(content, world.project_id, [CreateItem(library_flow)])
    own = VersionRef.parse(new_reference(saved, ProjectItemKind.WORKFLOW, library_flow.name))
    bound = await content.project_content.latest_version(world.project_id)
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate the fictional chronicle",
        workflow=own,
        bindings=world.bindings.model_copy(update={"content_version": str(bound)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )

    await merged(
        content,
        world.project_id,
        [ReplaceItem(item_id=bindings.item_id, content=bindings_artifact(ModuleKind.PROJECT))],
    )
    warm = await world.threads.runner.load(started.thread.thread_id)
    cold = await OutlineReader(content).path_outline(warm.path)
    latest = await content.project_content.latest_version(world.project_id)
    with pytest.raises(DmwError) as unpinned:
        await OutlineReader(content).outline(str(own), str(latest))

    assert warm.outline is not None
    assert cold is not None
    assert [step.key for step in warm.outline.steps] == ["annotate", "review", "propose"]
    assert cold.steps == warm.outline.steps
    assert unpinned.value.code is ErrorCode.DEFINITION_INVALID
