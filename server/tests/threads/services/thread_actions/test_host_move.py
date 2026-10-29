"""The host moves a live Thread to another of their online PCs (Terra TR-B1b-02): one
`went_live` entry names the new PC, and the Thread stays live. A turn still open on the PC it
leaves holds the move. Fictional people and devices only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId
from dmw.threads.domain.entries import HostingChange, HostingChangedPayload, HostingReason
from dmw.threads.domain.lifecycles import ThreadState
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _start(world: World, *, with_workflow: bool) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Thread that moves",
        workflow=world.workflow if with_workflow else None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="move",
    )
    return loaded.thread.thread_id


def _second_pc(world: World) -> ConnectorId:
    laptop = ConnectorId.generate()
    world.identity.connectors[laptop] = world.host
    return laptop


async def test_the_host_moves_a_live_thread_to_another_of_their_pcs(world: World) -> None:
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)

    async with connected(world), connected(world, connector_id=laptop):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        moved = await world.threads.hosting.attach(thread_id, laptop, world.host)

    assert (moved.view.state, moved.view.attached_connector) == (ThreadState.LIVE, str(laptop))
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    last = entries[-1].payload
    assert isinstance(last, HostingChangedPayload)
    assert (last.change, last.reason, last.connector_id) == (
        HostingChange.WENT_LIVE,
        HostingReason.ATTACHED,
        str(laptop),
    )


async def test_a_turn_open_on_the_pc_it_leaves_holds_the_move(world: World) -> None:
    thread_id = await _start(world, with_workflow=True)
    laptop = _second_pc(world)

    async with connected(world) as office, connected(world, connector_id=laptop):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await office.wait_for("turn.start")
        with pytest.raises(DmwError) as busy:
            await world.threads.hosting.attach(thread_id, laptop, world.host)

    assert busy.value.code is ErrorCode.THREAD_BUSY
    view = (await world.threads.runner.load(thread_id)).view
    assert view.attached_connector == str(world.connector_id)
