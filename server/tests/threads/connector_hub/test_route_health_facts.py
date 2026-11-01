"""A Thread's route health (CP-11, Q-93; SOT-06a): its facts carry module C's answer for
its replies' route on the attached connector, as dispatch would decide it, so the composer
says when the agent can't answer; a changed capability report tells its followers. Fictional
data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads import RouteUnavailability, thread_facts
from dmw.threads.events import ThreadStateChanged
from tests.threads.fictional_threads import capability_report
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_live_threads_facts_say_why_its_route_cant_run_as_its_report_changes(
    world: World,
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Ask about the fictional entry",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="health-start",
    )
    thread_id = loaded.thread.thread_id
    changed: list[ThreadId] = []

    async def note(event: ThreadStateChanged) -> None:
        changed.append(event.thread_id)

    world.events.subscribe(ThreadStateChanged, note)
    signed_out = capability_report()
    agents = signed_out["agents"]
    assert isinstance(agents, list)
    assert isinstance(agents[0], dict)
    signed_out["agents"] = [{**agents[0], "status": "not_logged_in"}]
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        facts = thread_facts(await world.threads.reads.overview(thread_id))
        assert facts.route_unavailable_because is None
        changed.clear()
        socket.push("capabilities.changed", {"report": signed_out})
        await socket.until_handled()
        assert changed == [thread_id]
        facts = thread_facts(await world.threads.reads.overview(thread_id))
        assert facts.route_unavailable_because is RouteUnavailability.NOT_LOGGED_IN
