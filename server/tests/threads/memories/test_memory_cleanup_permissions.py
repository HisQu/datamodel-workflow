"""Cleanup tool turns fail before mutations without the acting user's project rights.

Fictional memories and users in a disposable database only.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.threads import build_threads_module
from dmw.threads.domain.tool_turn_entries import ToolTurnFinishedPayload
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolValueOutput
from dmw.threads.preparation.step_catalogue.memory_cleanup_catalogue import CLEANUP_TOOLS
from tests.threads.memories.test_memories import _draft, _passage, _save, _thread
from tests.threads.memories.test_memory_cleanup_tools import CleanupPermission
from tests.threads.process_support import Proposal, tool_step, use, workflow
from tests.threads.services.tool_turns.test_tool_turns import _entries, _start
from tests.threads.support import FakeParticipants

if TYPE_CHECKING:
    from dmw.threads.preparation.step_catalogue.memory_cleanup_catalogue import CleanupTool
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize("tool", list(CLEANUP_TOOLS.values()), ids=lambda tool: tool.reference.name)
@pytest.mark.parametrize("allowed", [False, True])
async def test_cleanup_turn_checks_the_acting_user_before_changing_memories(
    world: World, tool: CleanupTool, *, allowed: bool
) -> None:
    permission = CleanupPermission(world, allowed=allowed)
    world.threads = build_threads_module(
        world.connection,
        world.dmw_settings.threads,
        content=world.content,
        events=world.events,
        identity=world.identity,
        tokens=world.tokens,
        upload_tokens=world.upload_tokens,
        participants=FakeParticipants(),
        knowledge=world.knowledge,
        now=world.clock.now,
        server_version="0.1.0-test",
        memory_permissions=permission,
        project_readers=world.project_readers,
    )
    memories = world.threads.memories.memories
    cleanup = world.threads.memories.cleanup
    entry = await _passage(world, await _thread(world))
    kept = await memories.keep(world.project_id, _draft(entry), world.host)
    proposal = await _save(world, entry)
    world.clock.advance(timedelta(days=91))
    if tool.reference.name in {"retire_stale_memories", "purge_memories"}:
        await cleanup.flag_unused(world.project_id, stale_after_days=90)
        world.clock.advance(timedelta(days=31))
    if tool.reference.name == "purge_memories":
        await cleanup.retire_stale(world.project_id, grace_days=30)
        world.clock.advance(timedelta(days=31))
    before = [await memories.visible(memory.memory_id, world.host) for memory in (kept, proposal)]
    permission.calls = 0  # keeping and saving asked too; count the cleanup's question

    items = Proposal(world)
    step = await items.add(
        tool_step(str(tool.reference), inputs={}, parameters={tool.parameter: tool.default_days})
    )
    pipeline = await items.add(workflow([use("cleanup", step)]))
    version = await items.merge()
    loaded = await _start(world, pipeline, version)
    # A server tool needs no connector: the advance the start woke runs it, right after
    # the start's answer (#281, F1).
    await world.threads.wakes.settled()
    entries = await _entries(world, loaded)
    (finished,) = [e.payload for e in entries if isinstance(e.payload, ToolTurnFinishedPayload)]
    assert permission.calls == 1
    assert finished.outcome.value == ("completed" if allowed else "failed")
    if allowed:
        assert finished.problem is None
        (output,) = [e.payload for e in entries if isinstance(e.payload, StepOutputPayload)]
        assert isinstance(output.output, ToolValueOutput)
        assert str(output.output.value).startswith("1 "), "the tool changed eligible memories"
    else:
        assert finished.problem is not None
        assert finished.problem.code == "permission_denied"
        assert "project administrator (manage_members)" in finished.problem.detail
        assert not any(isinstance(e.payload, StepOutputPayload) for e in entries)
        after = [
            await memories.visible(memory.memory_id, world.host) for memory in (kept, proposal)
        ]
        assert after == before, "refused tools leave every memory unchanged"
