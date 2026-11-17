"""Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL): "only people who may release may start and
answer a release Run; nobody finds out at its end", and Sol's round on 5beabbda8, P2-2: one
admission decision for every start, fork and switch, on the effective process schema and actor.

Each case sets a Run of the library's release Workflow going one way, by a person or for one.
Module A then says that person may not release: the start is refused before any Run is made, and
an automatic start's automation records why and stops asking. Fictional data only."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.content.public.git_host import UpdateRequestState
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import VersionRef
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.threads.batch_support import planned_batch, with_entries
from tests.threads.hub_support import connected
from tests.threads.services.tool_turns.test_release_workflow import release_pipeline
from tests.threads.source_update_support import advance, connect, connection_view, source
from tests.threads.support import FakeRunPermissions, World, build_world, threads_settings_toml

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable
    from pathlib import Path

    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import LoadedThread

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@dataclass
class Admitted:
    world: World
    permissions: FakeRunPermissions
    pipeline: VersionRef
    version: CollectionVersionRef
    """The project content the release Workflow was merged in."""
    runs_when_withdrawn: int | None = None

    async def withdraw(self) -> None:
        """Module A says from now on that the world's host may not release."""
        self.permissions.holders.clear()
        self.runs_when_withdrawn = await self.runs()

    async def runs(self) -> int:
        world = self.world
        return len(await world.threads.storage.threads.list_of_project(world.project_id, limit=50))

    async def start(self, workflow: VersionRef | None, key: str) -> LoadedThread:
        world = self.world
        return await world.threads.starts.start(
            project_id=world.project_id,
            title="Release the fictional register",
            workflow=workflow,
            bindings=world.bindings.model_copy(update={"content_version": str(self.version)}),
            settings=world.settings(),
            actor=world.host,
            client_key=key,
        )


@pytest_asyncio.fixture
async def admitted(tmp_path: Path) -> AsyncIterator[Admitted]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration=threads_settings_toml()
        + "\n[content.hosting]\nallow_local_mirrors = true\n",
    )
    async with mongo_test_connection(settings) as connection:
        built = await build_world(settings, connection)
        try:
            permissions = FakeRunPermissions({built.host})
            world = replace(built, threads=built.restarted(run_permissions=permissions))
            await world.threads.ensure_storage_ready()
            pipeline, version = await release_pipeline(world)
            yield Admitted(world, permissions, VersionRef.parse(pipeline), version)
        finally:
            await built.shut_down_threads()
            await built.check_engine.stop()


async def _person_starts(admitted: Admitted) -> None:
    await admitted.withdraw()
    await admitted.start(admitted.pipeline, "start")


async def _person_forks(admitted: Admitted) -> None:
    started = await admitted.start(admitted.pipeline, "start")
    await admitted.withdraw()
    await admitted.world.threads.starts.fork(
        started.thread.thread_id,
        at_entry=1,
        title="Fictional fork",
        bindings=None,
        workflow=None,
        continue_with_step=None,
        actor=admitted.world.host,
        client_key="fork",
    )


async def _host_switches(admitted: Admitted) -> None:
    free = await admitted.start(None, "free")
    await admitted.withdraw()
    await admitted.world.threads.switches.switch(
        free.thread.thread_id,
        workflow=admitted.pipeline,
        carried={},
        values={},
        expected_last_entry=free.view.last_number,
        actor=admitted.world.host,
    )


async def _person_plans_a_batch(admitted: Admitted) -> None:
    world = admitted.world
    corpus = await with_entries(world, 1)
    async with connected(world):
        pass  # The connector reports once, as a batch's plan requires.
    await admitted.withdraw()
    await planned_batch(world, corpus, workflow_version=(admitted.pipeline, admitted.version))


async def _starter_starts_a_planned_batch(admitted: Admitted) -> None:
    world = admitted.world
    corpus = await with_entries(world, 1)
    async with connected(world):
        pass
    batch = await planned_batch(
        world, corpus, workflow_version=(admitted.pipeline, admitted.version)
    )
    await admitted.withdraw()
    await world.threads.batches.controls.start(batch.batch_id, world.host)


@pytest.mark.parametrize(
    "start_path",
    [
        _person_starts,
        _person_forks,
        _host_switches,
        _person_plans_a_batch,
        _starter_starts_a_planned_batch,
    ],
)
async def test_a_release_run_is_refused_before_it_starts_to_anyone_who_may_not_release(
    admitted: Admitted, start_path: Callable[[Admitted], Awaitable[None]]
) -> None:
    # A batch's items, its plan step's sub-Runs and every other start go through the same
    # start or plan; the source update below is the one automatic start with its own record.
    with pytest.raises(DmwError) as refused:
        await start_path(admitted)

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details["action"] == "make_release"
    assert await admitted.runs() == admitted.runs_when_withdrawn, "the refusal made no Run"


async def test_an_automatic_source_update_for_a_host_who_may_not_release_ends_refused(
    admitted: Admitted, tmp_path: Path
) -> None:
    world = admitted.world
    upstream, version_a = await source(world, tmp_path)
    initial = await connect(world, version_a, str(admitted.pipeline))
    await admitted.withdraw()
    await advance(world, upstream, version_a)

    await world.threads.source_updates.sweep()
    await world.threads.source_updates.sweep()

    requests = (await connection_view(world, initial)).connection.requests
    assert requests, "the source moved, so its update was asked for"
    for request in requests:
        assert request.state is UpdateRequestState.FAILED, "ended, not tried again every sweep"
        assert request.detail
    assert await admitted.runs() == 0
