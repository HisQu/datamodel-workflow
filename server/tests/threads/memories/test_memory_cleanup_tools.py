"""The memory cleanup as built-in tools (memory.md MEM-6): each stateless operation is a tool
in the step catalogue, runs in the Thread's project with the step's period, and reports a
sentence. Also what a new Thread's reply turns may call. Fictional memories only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads import MemoryRights, MemoryState, PersonalMemoryPolicyName
from dmw.threads.memories import MEMORY_REPLY_TOOLS
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOLS, ThreadsStepCatalogue
from dmw.threads.preparation.step_catalogue.memory_cleanup_catalogue import (
    CLEANUP_TOOLS,
    EXPIRE_MEMORY_PROPOSALS,
    FLAG_UNUSED_MEMORIES,
    PURGE_MEMORIES,
    REPORT_OUTPUT,
    RETIRE_STALE_MEMORIES,
)
from dmw.threads.services.tool_turns.memory_cleanup_tools import MemoryCleanupTools
from tests.content.process.item_checks import support
from tests.threads.memories.test_memories import _draft, _passage, _save, _thread

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.public.process import BuiltinToolRef
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.preparation.step_catalogue.memory_cleanup_catalogue import CleanupTool
    from tests.threads.support import World


class CleanupPermission:
    def __init__(self, world: World, *, allowed: bool = True) -> None:
        self.world = world
        self.allowed = allowed
        self.calls = 0

    async def rights(self, project_id: ProjectId, user: UserId) -> MemoryRights:
        """Reading; administering, which the cleanup needs, as `allowed` says."""
        assert project_id == self.world.project_id
        assert user == self.world.host
        self.calls += 1
        return MemoryRights(read=True, administer=self.allowed)

    async def personal_policy(self, user: UserId) -> PersonalMemoryPolicyName:  # noqa: ARG002 - one host
        """The host's agents' saves wait for them, so there is a proposal to expire."""
        return "confirm"


def test_the_four_cleanup_operations_are_catalogue_tools_with_a_period_each() -> None:
    catalogue = ThreadsStepCatalogue()
    assert [tool.reference.name for tool in CLEANUP_TOOLS.values()] == [
        "flag_unused_memories",
        "retire_stale_memories",
        "expire_memory_proposals",
        "purge_memories",
    ]
    listed = {entry.reference for entry in catalogue.listing().builtin_tools}
    assert set(CLEANUP_TOOLS) <= listed
    for reference, tool in CLEANUP_TOOLS.items():
        interface = BUILTIN_TOOLS[reference]
        assert list(interface.parameters) == [tool.parameter]
        assert list(interface.outputs) == [REPORT_OUTPUT]
        assert catalogue.builtin_tool(reference) is interface


@pytest.mark.parametrize("tool", list(CLEANUP_TOOLS.values()), ids=lambda tool: tool.reference.name)
def test_a_step_may_name_a_cleanup_tool_with_its_period_and_no_inputs(tool: CleanupTool) -> None:
    def cleanup_step(days: int) -> dict[str, JsonValue]:
        return support.tool_step(
            tool=str(tool.reference), inputs={}, parameters={tool.parameter: days}
        )

    assert support.paths(support.step(cleanup_step(tool.default_days))) == set()
    assert support.paths(support.step(cleanup_step(0))) != set(), "a period is at least one day"


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_each_tool_moves_memories_in_the_threads_project_and_reports_a_sentence(
    world: World,
) -> None:
    memories = world.threads.memories.memories
    permission = CleanupPermission(world)
    tools = MemoryCleanupTools(world.threads.memories.cleanup, permission)
    entry = await _passage(world, await _thread(world))
    unused = await memories.keep(world.project_id, _draft(entry), world.host)
    world.memory_permissions.personal_policies[world.host] = "confirm"
    proposal = await _save(world, entry)

    async def run(tool: BuiltinToolRef, period: str, days: int) -> object:
        report = await tools.run(tool, world.project_id, {period: days}, actor=world.host)
        return report[REPORT_OUTPUT].value

    world.clock.advance(timedelta(days=15))
    assert await run(EXPIRE_MEMORY_PROPOSALS.reference, "proposal_expiry_days", 14) == (
        "1 unanswered memory proposals discarded."
    )
    assert await run(FLAG_UNUSED_MEMORIES.reference, "stale_after_days", 90) == (
        "0 unused memories flagged as stale."
    )
    world.clock.advance(timedelta(days=91))
    assert await run(FLAG_UNUSED_MEMORIES.reference, "stale_after_days", 90) == (
        "1 unused memories flagged as stale."
    )
    assert (await memories.visible(unused.memory_id, world.host)).state is MemoryState.STALE
    world.clock.advance(timedelta(days=31))
    assert await run(RETIRE_STALE_MEMORIES.reference, "grace_days", 30) == (
        "1 stale memories retired."
    )
    assert (await memories.visible(unused.memory_id, world.host)).state is MemoryState.RETIRED
    assert await run(PURGE_MEMORIES.reference, "retention_days", 30) == (
        "1 retired and discarded memories deleted."
    ), "the discarded proposal is past retention, the memory retired just now is not"
    with pytest.raises(DmwError):
        await memories.visible(proposal.memory_id, world.host)
    world.clock.advance(timedelta(days=31))
    assert await run(PURGE_MEMORIES.reference, "retention_days", 30) == (
        "1 retired and discarded memories deleted."
    )
    with pytest.raises(DmwError):
        await memories.visible(unused.memory_id, world.host)
    assert permission.calls == 6, "each step checks the acting user's current rights"


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_cleanup_tool_without_its_period_is_refused(world: World) -> None:
    tools = MemoryCleanupTools(world.threads.memories.cleanup, CleanupPermission(world))
    with pytest.raises(DmwError) as refused:
        await tools.run(FLAG_UNUSED_MEMORIES.reference, world.project_id, {}, actor=world.host)
    assert refused.value.code is ErrorCode.INVALID_VALUE


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_new_thread_may_read_memories_in_its_replies_and_an_explicit_choice_stands(
    world: World,
) -> None:
    default = world.threads.starts.default_settings()
    assert default.reply_tools.dmw == list(MEMORY_REPLY_TOOLS)
    assert "save_memory" not in default.reply_tools.dmw
    started = await world.threads.starts.start(
        project_id=world.project_id,
        title="A Thread with its own tools (fictional)",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="own-tools",
    )
    assert started.view.settings.reply_tools.dmw == world.settings().reply_tools.dmw
