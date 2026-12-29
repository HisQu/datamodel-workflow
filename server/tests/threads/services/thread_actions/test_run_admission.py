"""Spec: Johannes, 17 Nov 09:07 (IM-DATA-MODEL): "only people who may release may start and
answer a release Run; nobody finds out at its end", and Sol's round on 5beabbda8, P2-2: one
admission decision for every start, fork and switch, on the effective process schema and actor.

Each case sets a Run of the library's release Workflow going one way, by a person or for one.
Module A then says that person may not release: the start is refused before any Run is made, and
an automatic start's automation records why and stops asking; an answer, and every way to become
the Run's host, is refused as the start is. Fictional data only."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.api.routes.content.git_host.connections import ConnectionBody
from dmw.api.routes.threads.bodies import IncomingHostOfferBody
from dmw.content.public.git_host import UpdateRequestState
from dmw.content.public.reviews import ReviewDecisionKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ConnectorId, HostOfferId, UserId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.run_scope import RunScope
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings
from tests.support import in_a_strict_team
from tests.threads.batch_support import planned_batch, with_entries
from tests.threads.hub_support import connected
from tests.threads.removed_projects import every_project
from tests.threads.services.thread_actions.test_change_set_reviews import _answer, _review_waiting
from tests.threads.services.tool_turns.test_release_workflow import release_pipeline, release_steps
from tests.threads.source_update_support import connect, connection_view, source, update_now
from tests.threads.support import (
    FakeRunPermissions,
    World,
    build_world,
    threads_settings_toml,
)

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
        return len(
            await world.threads.storage.threads.list_of_project(
                world.project_id, runs=RunScope.whole([world.project_id]), limit=50
            )
        )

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
        project_id=admitted.world.project_id,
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


async def test_a_refused_source_update_says_which_permission_its_host_lacks_until_asked_again(
    admitted: Admitted, tmp_path: Path
) -> None:
    # Spec: Sol's fix check on a0cf42063: the refusal is one of the update's typed outcomes, shown
    # as the connection API serves it, and "Update now" starts the Run once the host may.
    world = admitted.world
    _, version = await source(world, tmp_path)
    initial = await connect(world, version, str(admitted.pipeline))
    await admitted.withdraw()
    await world.threads.source_updates.sweep()
    await world.threads.source_updates.sweep()

    served = ConnectionBody.of(await connection_view(world, initial)).model_dump(mode="json")
    assert [(request["state"], request["failure"]) for request in served["requests"]] == [
        ("failed", "host_may_not_release")
    ], "one typed outcome, not a free message, and not tried again"
    assert await admitted.runs() == 0

    admitted.permissions.holders.add(world.host)
    await update_now(world, initial)
    await world.threads.source_updates.sweep()
    (request,) = (await connection_view(world, initial)).connection.requests
    assert request.state is UpdateRequestState.STARTED
    assert request.thread is not None
    assert await admitted.runs() == 1


async def test_a_change_set_reviewer_who_may_not_release_is_refused_and_nothing_is_recorded(
    admitted: Admitted,
) -> None:
    # Spec: Sol's round on 5beabbda8, P2-3: a review's curators answer by their own rules and by
    # what the Run's Workflow needs; here a release follows the review.
    world = admitted.world
    loaded, request, change_set = await _review_waiting(
        world, then=lambda proposal: release_steps(proposal, "release_")
    )
    curator = UserId.generate()
    world.curation.curators.add(curator)
    with pytest.raises(DmwError) as refused:
        await _answer(
            world, loaded, request, ReviewDecisionKind.APPROVE, change_set.head, by=curator
        )

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details["action"] == "make_release"
    review = await world.content.reviews.review_view(
        ChangeSetId.parse(change_set.change_set_id),
        caller_covered=frozenset(),
        second_reviewer_required=in_a_strict_team,
    )
    assert list(review.decisions) == [], "module B recorded no decision"
    after = await world.threads.runner.load(loaded.thread.thread_id)
    assert not any(isinstance(entry.payload, HumanInputPayload) for entry in after.path)
    assert after.view.open_human_step is not None


type HostingPath = Callable[[Admitted, LoadedThread, UserId, ConnectorId], Awaitable[None]]
"""One way a person becomes a Run's host."""


async def _asks_for_the_host_role(
    admitted: Admitted, run: LoadedThread, taker: UserId, connector: ConnectorId
) -> None:
    await admitted.world.threads.offers.request_host(
        run.thread.thread_id, connector_id=connector, settings=None, actor=taker
    )


async def _accepts_the_hosts_offer(
    admitted: Admitted, run: LoadedThread, taker: UserId, connector: ConnectorId
) -> None:
    offers = admitted.world.threads.offers
    offer = await offers.offer_host(run.thread.thread_id, taker, admitted.world.host)
    await offers.accept(
        HostOfferId(offer.offer_id),
        connector_id=connector,
        expected_last_entry=run.view.last_number,
        actor=taker,
    )


async def _host_approves_a_request(
    admitted: Admitted, run: LoadedThread, taker: UserId, connector: ConnectorId
) -> None:
    """The person could answer when they asked; by the approval they no longer may."""
    offers = admitted.world.threads.offers
    admitted.permissions.holders.add(taker)
    request = await offers.request_host(
        run.thread.thread_id, connector_id=connector, settings=None, actor=taker
    )
    admitted.permissions.holders.discard(taker)
    await offers.approve(
        HostOfferId(request.offer_id),
        expected_last_entry=run.view.last_number,
        actor=admitted.world.host,
    )


async def _becomes_host_by(
    admitted: Admitted,
    workflow: VersionRef | None,
    path: HostingPath,
) -> tuple[LoadedThread, UserId]:
    world = admitted.world
    run = await admitted.start(workflow, "hosted")
    taker = UserId.generate()
    connector = ConnectorId.generate()
    world.identity.connectors[connector] = taker
    async with connected(world, connector_id=connector):
        await path(admitted, run, taker, connector)
    return run, taker


@pytest.mark.parametrize(
    "hosting_path",
    [_asks_for_the_host_role, _accepts_the_hosts_offer, _host_approves_a_request],
)
async def test_nobody_becomes_a_release_runs_host_who_may_not_release(
    admitted: Admitted,
    hosting_path: HostingPath,
) -> None:
    # Spec: the orchestrator on 710adf694: taking the host role, by asking, by accepting an offer
    # or by the host's approval, passes RunAdmission for the Run's Workflow and the person who
    # would become host, so no Run gets a host who may not answer its steps.
    world = admitted.world
    with pytest.raises(DmwError) as refused:
        await _becomes_host_by(admitted, admitted.pipeline, hosting_path)

    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert refused.value.details["action"] == "make_release"
    (run_id,) = [
        thread.thread_id
        for thread in await world.threads.storage.threads.list_of_project(
            world.project_id, runs=RunScope.whole([world.project_id]), limit=50
        )
    ]
    after = await world.threads.runner.load(run_id)
    assert after.view.host == str(world.host), "the host role stayed where it was"


@pytest.mark.parametrize("hosting_path", [_accepts_the_hosts_offer, _host_approves_a_request])
async def test_a_run_that_needs_nothing_passes_to_any_participant_as_before(
    admitted: Admitted,
    hosting_path: HostingPath,
) -> None:
    run, taker = await _becomes_host_by(admitted, None, hosting_path)

    after = await admitted.world.threads.runner.load(run.thread.thread_id)
    assert after.view.host == str(taker)


async def test_the_host_reads_beside_a_request_that_its_asker_may_no_longer_release(
    admitted: Admitted,
) -> None:
    # Spec: Sol on 09cfe156d, P2 3: a person who asked for a release Run's host role while they
    # could release, and lost it since, can't be handed it; the host's inbox serves module A's
    # refusal of them through RunAdmission, so "Hand it over" is locked before it is pressed.
    world = admitted.world
    offers = world.threads.offers
    run = await admitted.start(admitted.pipeline, "hosted")
    taker = UserId.generate()
    connector = ConnectorId.generate()
    world.identity.connectors[connector] = taker
    admitted.permissions.holders.add(taker)
    async with connected(world, connector_id=connector):
        await offers.request_host(
            run.thread.thread_id, connector_id=connector, settings=None, actor=taker
        )
    (admitted_request,) = await offers.open_offers_to(world.host, readable=every_project)
    assert admitted_request.taker_refusal is None

    admitted.permissions.holders.discard(taker)
    (refused_request,) = await offers.open_offers_to(world.host, readable=every_project)

    served = IncomingHostOfferBody.of_open(refused_request, {}, world.clock.now())
    assert served.taker_refusal is not None
    assert served.taker_refusal.model_dump(mode="json", include={"action", "refusal"}) == {
        "action": "make_release",
        "refusal": "missing_permission",
    }
