"""Spec: Sol's fix check on a4086e0a7, against the orchestrator's walk 5 on 09cfe156d, fault A:
a process schema's completion doesn't end a Run, which goes on with messages and agent replies
and may run a step again (FR-THREAD-4/6). An offer of its host role stays listed and is accepted
in the same Run once its process schema completed; only a closed Run takes no hand-off, and its
offers leave (the orchestrator's walk 4 on 07cdaf562). Through the real offers service over a
disposable MongoDB; fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import ConnectorId, HostOfferId, UserId
from dmw.kernel.refs import VersionRef
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.removed_projects import every_project
from tests.threads.services.thread_actions.test_fork_onto_new_versions import (
    CONFIRM,
    DESCRIBE,
    _answer,
)

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def test_an_offer_on_a_completed_open_run_is_accepted_and_one_on_a_closed_run_leaves(
    world: World,
) -> None:
    proposal = Proposal(world)
    describe, confirm = await proposal.add(DESCRIBE), await proposal.add(CONFIRM)
    pipeline = await proposal.add(workflow([use("describe", describe), use("confirm", confirm)]))
    version = await proposal.merge()
    run = await world.threads.starts.start(
        project_id=world.project_id,
        title="Describe a fictional entry",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = run.thread.thread_id
    offers = world.threads.offers
    recipient = UserId.generate()
    connector = ConnectorId.generate()
    world.identity.connectors[connector] = recipient
    offer = await offers.offer_host(thread_id, recipient, world.host)
    await _answer(world, run, "describe")
    await _answer(world, run, "confirm")
    completed = await world.threads.runner.load(thread_id)
    assert completed.view.workflow_completed

    listed = [
        str(open_offer.offer.offer_id)
        for open_offer in await offers.open_offers_to(recipient, readable=every_project)
    ]
    assert listed == [str(offer.offer_id)], "completion doesn't end the Run"
    async with connected(world, connector_id=connector):
        taken = await offers.accept(
            HostOfferId(offer.offer_id),
            connector_id=connector,
            expected_last_entry=completed.view.last_number,
            actor=recipient,
        )
    assert taken.view.host == str(recipient), "the same Run goes on with its new host"

    await offers.offer_host(thread_id, world.host, recipient)
    assert len(await offers.open_offers_to(world.host, readable=every_project)) == 1
    await world.threads.hosting.close(thread_id, recipient, actor_administers_project=False)
    assert await offers.open_offers_to(world.host, readable=every_project) == [], (
        "a closed Run takes no hand-off"
    )
