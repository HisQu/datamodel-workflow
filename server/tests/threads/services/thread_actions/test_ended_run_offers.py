"""Spec: the orchestrator's walk 5 on 09cfe156d, fault A: an offer of a Run's host role, or a
request for it, is listed while it can still be accepted. A Run whose Workflow completed has
ended, as a closed one has: its offers and requests leave the inbox, and none is accepted or
made. Through the real offers service over a disposable MongoDB; fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, HostOfferId, UserId
from dmw.kernel.refs import VersionRef
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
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


async def test_an_offer_and_a_request_leave_when_the_runs_workflow_completes(
    world: World,
) -> None:
    proposal = Proposal(world)
    steps = [
        use("describe", await proposal.add(DESCRIBE)),
        use("confirm", await proposal.add(CONFIRM)),
    ]
    pipeline = await proposal.add(workflow(steps))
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
    recipient, asker = UserId.generate(), UserId.generate()
    connector = ConnectorId.generate()
    world.identity.connectors[connector] = asker
    offer = await offers.offer_host(thread_id, recipient, world.host)
    async with connected(world, connector_id=connector):
        await offers.request_host(thread_id, connector_id=connector, settings=None, actor=asker)
    assert len(await offers.open_offers_to(recipient)) == 1
    assert len(await offers.open_offers_to(world.host)) == 1

    await _answer(world, run, "describe")
    await _answer(world, run, "confirm")
    completed = await world.threads.runner.load(thread_id)
    assert completed.view.workflow_completed

    assert await offers.open_offers_to(recipient) == [], "its Run has ended"
    assert await offers.open_offers_to(world.host) == [], "nor a request for its host role"
    for refused in (
        offers.accept(
            HostOfferId(offer.offer_id),
            connector_id=connector,
            expected_last_entry=completed.view.last_number,
            actor=recipient,
        ),
        offers.offer_host(thread_id, recipient, world.host),
    ):
        with pytest.raises(DmwError) as ended:
            await refused
        assert ended.value.code is ErrorCode.ILLEGAL_STATE_TRANSITION
        assert ended.value.details["refusal"] == "completed"
