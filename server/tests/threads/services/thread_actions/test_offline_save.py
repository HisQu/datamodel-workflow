"""The server saves a live Thread whose PC stayed away past the grace (T-8): its list line, the
stored record the Thread list reads, says what its page says, and the list's live feed is told
(W-22 X02, one status on a Thread's list line and its page). The sweep that saves it waits on
no Run's work. Fictional people and devices only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.threads import thread_facts
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.events import ThreadListingChanged
from dmw.threads.services.thread_actions.thread_control import Hosting
from dmw.threads.services.turns.runner import Runner
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import ConnectorId, ThreadId
    from dmw.threads.domain.entries import HostingReason
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PAST_THE_GRACE: Final = timedelta(seconds=61)
SWEEP_SECONDS: Final = 10.0
"""How long the sweep may take with every Run's work held; it waits on none."""


async def _started(world: World, key: str) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title=f"A fictional Thread whose PC goes away ({key})",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key=key,
    )
    return loaded.thread.thread_id


async def _left_live(world: World, *keys: str) -> list[ThreadId]:
    """Threads live on the world's PC, which then goes away."""
    threads = [await _started(world, key) for key in keys]
    async with connected(world):
        for thread_id in threads:
            await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    return threads


async def test_the_offline_save_moves_the_list_line_and_tells_the_list(world: World) -> None:
    """Spec: W-22 X02; the orchestrator, 4 Nov 13:01, from the walks of 4 Nov
    (dmw-sandbox-badge-states-walk-c35754e5-b84a, dmw-sandbox-tool-run-walk-3b5f486f-3dad): after
    the server saved a Run whose PC stayed away, its page said saved while the Runs list, even
    after a full page load, still showed it connected and working."""
    (thread_id,) = await _left_live(world, "away")
    told: list[ThreadId] = []

    async def heard(event: ThreadListingChanged) -> None:
        told.append(event.thread_id)

    world.events.subscribe(ThreadListingChanged, heard)
    world.clock.advance(PAST_THE_GRACE)
    await world.threads.maintenance.sweep()

    page = thread_facts(await world.threads.reads.overview(thread_id))
    line = await world.threads.reads.listing(thread_id)
    assert page.state is ThreadState.SAVED
    assert line is not None
    assert (line.state, line.projection.display_status) == (
        page.state,
        page.projection.display_status,
    )
    assert thread_id in told, "the list's live feed hears of the saved Thread"


async def test_the_offline_sweep_waits_on_no_runs_work(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: Sol high r1 on this fix (P2): the runner's advance may run a queued built-in tool
    inline, so a sweep that advanced each Run it saves would wait on that work before it closes
    sessions and saves the next Run. With every Run's work held, the sweep saves both Runs."""
    threads = await _left_live(world, "away-first", "away-second")
    held = asyncio.Event()

    async def held_advance(_runner: Runner, _thread_id: ThreadId) -> None:
        await held.wait()

    monkeypatch.setattr(Runner, "advance", held_advance)
    world.clock.advance(PAST_THE_GRACE)
    await asyncio.wait_for(world.threads.maintenance.sweep(), timeout=SWEEP_SECONDS)

    lines = [await world.threads.reads.listing(thread_id) for thread_id in threads]
    assert [line.state if line is not None else None for line in lines] == [ThreadState.SAVED] * 2


async def test_the_offline_sweep_saves_the_other_runs_past_one_that_fails(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: T-8 for every Run: one whose save fails for a reason DMW doesn't know waits for the
    next sweep, which saves it; the others are saved now."""
    threads = await _left_live(world, "away-first", "away-second")
    save = Hosting.save_after_offline
    failed: list[ThreadId] = []

    async def failing_once(
        hosting: Hosting, thread_id: ThreadId, reason: HostingReason, *, connector_id: ConnectorId
    ) -> None:
        if not failed:
            failed.append(thread_id)
            raise RuntimeError(thread_id)
        await save(hosting, thread_id, reason, connector_id=connector_id)

    async def states() -> dict[ThreadId, ThreadState]:
        lines = [(each, await world.threads.reads.listing(each)) for each in threads]
        return {thread_id: line.state for thread_id, line in lines if line is not None}

    monkeypatch.setattr(Hosting, "save_after_offline", failing_once)
    world.clock.advance(PAST_THE_GRACE)
    await world.threads.maintenance.sweep()
    (other,) = set(threads) - set(failed)
    assert await states() == {failed[0]: ThreadState.LIVE, other: ThreadState.SAVED}

    await world.threads.maintenance.sweep()
    assert set((await states()).values()) == {ThreadState.SAVED}
