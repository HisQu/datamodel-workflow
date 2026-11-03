"""F162: a request is answered once its entry is written; the runner prepares what became
due afterwards, by itself (threads.md T-7: the runner advances after every append that can
change what is due). Found live: a run to "Korpus einbetten"'s first step froze its corpus-wide
input inside the request, the proxy gave up after 60 s and the Run said "the server does not
answer"; a restart would have frozen it again inside startup recovery, ahead of every other
Thread. Fictional data only."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.refs import VersionRef
from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.frozen_scopes.service import SourceInputs
from dmw.threads.services.turns.runner import Runner
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, expand_tool, tool_step, use, workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.process import SourceScopeSelector
    from dmw.kernel.ids import ThreadId
    from dmw.threads import ThreadEntry
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.frozen_scopes.models import FrozenScope
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ANSWERED_WITHIN: Final = 10.0
"""Far above writing one entry; the preparation the tests hold never ends by itself."""
FEATURES: Final = [TOOL_RUNS, "source_inputs/1"]
"""A connector that runs tools reading frozen scopes."""

CORPUS_UNITS: Final[JsonValue] = {
    "units": {
        "source": "selector",
        "selector": {"kind": "source_scope", "version": 1, "scope": {"corpus": "bound"}},
    }
}


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


@dataclass
class HeldPreparation:
    """Freezing a step's input waits until the test releases it."""

    started: asyncio.Event = field(default_factory=asyncio.Event)
    release: asyncio.Event = field(default_factory=asyncio.Event)


def _hold_freezing(monkeypatch: pytest.MonkeyPatch) -> HeldPreparation:
    held = HeldPreparation()
    freeze = SourceInputs.freeze

    async def slow(
        sources: SourceInputs, selector: SourceScopeSelector, bindings: ThreadBindings
    ) -> FrozenScope:
        held.started.set()
        await held.release.wait()
        return await freeze(sources, selector, bindings)

    monkeypatch.setattr(SourceInputs, "freeze", slow)
    return held


async def _corpus_step_thread(world: World) -> ThreadId:
    """A Run whose one step, on request, reads every document of the bound corpus."""
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool, inputs=CORPUS_UNITS))
    pipeline = await proposal.add(workflow([use("expand", step, start="on_request")]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Expand a fictional corpus",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    return loaded.thread.thread_id


async def _run_to(world: World, thread_id: ThreadId) -> ThreadEntry:
    view = (await world.threads.runner.load(thread_id)).view
    return await world.threads.hosting.workflow_action(
        thread_id,
        event=WorkflowEventKind.RUN_TO,
        step_key="expand",
        expected_last_entry=view.last_number,
        actor=world.host,
    )


async def _requested(world: World, thread_id: ThreadId) -> list[ToolTurnRequestedPayload]:
    return [
        entry.payload
        for entry in (await world.threads.runner.load(thread_id)).path
        if isinstance(entry.payload, ToolTurnRequestedPayload)
    ]


async def test_a_run_to_is_answered_before_its_step_is_prepared(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    thread_id = await _corpus_step_thread(world)
    held = _hold_freezing(monkeypatch)
    async with connected(world, features=FEATURES) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        async with asyncio.timeout(ANSWERED_WITHIN):
            entry = await _run_to(world, thread_id)
            # The runner prepares the step after the answer, by itself.
            await held.started.wait()
        assert isinstance(entry.payload, WorkflowEventPayload)
        assert entry.payload.event is WorkflowEventKind.RUN_TO
        assert not socket.of_type("turn.start")

        held.release.set()
        await socket.wait_for("turn.start")
    assert len(await _requested(world, thread_id)) == 1


async def test_startup_recovery_waits_for_no_threads_preparation(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    thread_id = await _corpus_step_thread(world)
    async with connected(world, features=FEATURES):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)

        async def stopped(runner: Runner, _: ThreadId) -> None:
            """The server stops after writing the run, before the runner decides on it."""
            del runner

        monkeypatch.setattr(Runner, "advance", stopped)
        await _run_to(world, thread_id)
        await world.threads.wakes.settled()  # a woken advance, if any, met the stopped server
        monkeypatch.undo()

    restarted = world.restarted()
    world.threads = restarted
    held = _hold_freezing(monkeypatch)
    async with connected(world, features=FEATURES) as socket:
        async with asyncio.timeout(ANSWERED_WITHIN):
            await restarted.recover()
            await held.started.wait()
        assert not socket.of_type("turn.start")

        held.release.set()
        await socket.wait_for("turn.start")
    assert len(await _requested(world, thread_id)) == 1
