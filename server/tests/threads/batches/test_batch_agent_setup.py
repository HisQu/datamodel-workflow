"""Batch children run with DMW only (agent-profiles.md AP-6), with a disposable MongoDB and a
fake connector. Fictional register entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads import AgentSetupKind
from tests.threads.batch_support import (
    finish,
    planned_batch,
    settle,
    started_turn_ids,
    started_turns,
    with_entries,
)
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_every_child_turn_asks_for_dmw_only_though_the_host_extends(world: World) -> None:
    """Batch runs compare across people and PCs (agent-profiles.md AP-6): each child's turn
    asks the connector for DMW only, while the host's own Thread settings say `extend`."""
    version = await with_entries(world, 1)
    async with connected(world) as socket:
        batch = await planned_batch(world, version, concurrency=2)
        assert batch.thread_settings.agent_setup is AgentSetupKind.EXTEND
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        await settle(world, socket)
        assert [turn["agent_setup"] for turn in started_turns(socket)] == ["dmw_only", "dmw_only"]
        for turn_id in started_turn_ids(socket):
            await finish(socket, turn_id)
        await settle(world, socket)
