"""A deleted project's Threads decide, run and send nothing until it is restored (F121); a
turn whose host may no longer read the project ends instead (SOT-01b). Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import pytest

from dmw.kernel.events import ProjectLifecycleChanged
from dmw.threads import TurnState
from dmw.threads.domain.turn_entries import TurnFinishedPayload
from dmw.threads.services.turns.turn_access import TurnAccess
from tests.support import at
from tests.threads.connector_hub.test_agent_slot_wait import _ask, _free_thread
from tests.threads.connector_hub.test_connector_hub import _kinds, _turn_state, _workflow_thread
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected
from tests.threads.services.mcp_calls.run_tool_support import reached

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
        # Await hello's dispatch pass too; runner.advance above has already completed.
        await socket.until_handled()
        assert socket.of_type("turn.start") == [], "nothing goes to the connector"

        removed.clear()
        await world.threads.runner.advance(thread_id)
        await socket.wait_for("turn.start")

    # The turn was sent but never accepted: a reconnect sends it again, unless the project
    # was deleted meanwhile.
    removed.add(world.project_id)
    async with connected(world) as again:
        # Await the hello handler's complete replay pass before checking no resend.
        await again.until_handled()
        assert again.of_type("turn.start") == [], "no resend for a deleted project"

    removed.clear()
    async with connected(world) as restored:
        await restored.wait_for("turn.start")


async def test_a_turn_whose_host_lost_read_access_ends_on_reconnect_unsent(world: World) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
    # Sent, never accepted: a reconnect sends it again while the host may read the project.
    world.project_readers.ended.add(world.host)
    tokens_before = dict(world.tokens.issued)

    async with connected(world) as again:
        await again.until_handled()
        assert again.of_type("turn.start") == [], "nothing goes to the connector"
    assert world.tokens.issued == tokens_before, "no new MCP token"
    assert await _turn_state(world.threads, turn_id) is TurnState.FAILED
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    (finished,) = (e.payload for e in entries if isinstance(e.payload, TurnFinishedPayload))
    assert finished.problem is not None
    assert finished.problem.details == {"reason": "project_access_ended"}
    assert finished.problem.code == "permission_denied"
    record = await world.threads.storage.threads.find(loaded.thread.thread_id)
    assert record is not None
    assert record.open_turn_id is None, "the Run goes on past the ended turn"


async def test_a_reply_refused_at_its_first_send_is_not_requested_again(world: World) -> None:
    """Its messages are pending again (nothing was paid), so deciding again would loop."""
    thread_id = await _free_thread(world)
    world.project_readers.ended.add(world.host)
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, "Who petitioned?", "ask")
    assert socket.of_type("turn.start") == []
    kinds = [e.kind.value for e in await world.threads.reads.entries(thread_id, after=0, limit=99)]
    assert (kinds.count("turn_requested"), kinds.count("turn_finished")) == (1, 1)


@pytest.mark.parametrize("saved", [False, True], ids=["live", "saved"])
async def test_a_turn_that_finishes_while_deleted_goes_on_after_the_restore(
    world: World, *, saved: bool
) -> None:
    """No hand on `advance`: module A's announcement of the restore is what moves it on, a
    saved Thread's too."""
    loaded = await _workflow_thread(world)
    thread_id = loaded.thread.thread_id

    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        # Await the persisted acceptance before deleting the project.
        await reached(world, at(socket.of_type("turn.start")[0], "payload"))

        world.removed_projects.removed.add(world.project_id)
        if saved:
            await world.threads.hosting.detach(thread_id, world.host)
        socket.push("turn.finished", finished_payload(turn_id))
        await socket.wait_for("turn.finished.ack")
        # Await turn.finished's runner pass, which finishes after its acknowledgement.
        await socket.until_handled()
        assert "workflow_event" not in await _kinds(world.threads, loaded), "held while deleted"

        world.removed_projects.removed.clear()
        await world.events.publish(ProjectLifecycleChanged(project_id=world.project_id))
        # publish above awaited the restore handler and its runner pass.
        assert "workflow_event" in await _kinds(world.threads, loaded), "goes on after restore"


@pytest.mark.parametrize(
    ("deleted", "refused"),
    [
        ((True, False), "resource_not_found"),  # restored between the questions
        ((False, True), "resource_not_found"),  # deleted between them
        ((False, False), "permission_denied"),
    ],
)
async def test_a_deletion_or_restore_between_two_questions_is_no_lost_access(
    world: World, *, deleted: tuple[bool, bool], refused: str
) -> None:
    """Spec: F121: a project deleted before the asking or during it holds the turn. Deleted and
    restored within one single question is not told apart: Run or Try again recovers that."""
    readers, removed = AsyncMock(), AsyncMock()
    readers.may_read.return_value = False
    removed.is_removed.side_effect = deleted
    access = TurnAccess(readers, world.threads.storage, world.threads.results, removed)
    error = await access.reading_refusal(world.project_id, world.host)
    assert error is not None
    assert error.code.identifier == refused
