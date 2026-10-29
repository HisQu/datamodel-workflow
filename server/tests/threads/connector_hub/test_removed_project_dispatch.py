"""A deleted project's Threads decide, run and send nothing until it is restored (F121).
Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from tests.threads.connector_hub.test_connector_hub import _workflow_thread
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_deleted_projects_step_waits_for_a_restore(world: World) -> None:
    loaded = await _workflow_thread(world)
    thread_id = loaded.thread.thread_id
    removed = world.removed_projects.removed
    removed.add(world.project_id)

    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.runner.advance(thread_id)
        await asyncio.sleep(0.3)
        assert socket.of_type("turn.start") == [], "nothing goes to the connector"

        removed.clear()
        await world.threads.runner.advance(thread_id)
        await socket.wait_for("turn.start")

    # The turn was sent but never accepted: a reconnect sends it again, unless the project
    # was deleted meanwhile.
    removed.add(world.project_id)
    async with connected(world) as again:
        await asyncio.sleep(0.3)
        assert again.of_type("turn.start") == [], "no resend for a deleted project"

    removed.clear()
    async with connected(world) as restored:
        await restored.wait_for("turn.start")
