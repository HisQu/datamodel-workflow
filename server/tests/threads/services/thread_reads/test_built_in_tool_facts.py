"""Spec: package run-needs-honest (Sol review r2). The server runs a built-in tool (P-3), so a Run
with no PC attached never says its PC is offline for one: not once its turn record is written,
and not before, as the runner appends the request first and writes the record after it, and the
live state is read in between. Fictional texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.events import EventBus
from dmw.kernel.ids import TurnId
from dmw.threads import thread_facts
from dmw.threads.domain.entries import SYSTEM_AUTHOR
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.thread_status import StepDisplayState, ThreadDisplayStatus
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from tests.threads.services.thread_log.test_thread_log import _free_thread
from tests.threads.tool_turn_log import built_in_tool_request

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_a_built_in_tool_never_waits_offline_before_its_record(world: World) -> None:
    loaded = await _free_thread(world)
    log = ThreadLog(world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=5)
    turn = TurnId.generate()
    request = built_in_tool_request(turn, step_key=None, based_on_entry=1)
    draft = EntryDraft(author=SYSTEM_AUTHOR, payload=request, turn_id=turn)
    await log.append(loaded.thread, draft, expected_last=1)

    facts = thread_facts(await world.threads.reads.overview(loaded.thread.thread_id))
    open_turn = facts.detail.open_turn

    assert facts.state is ThreadState.SAVED, "no PC is attached"
    assert open_turn is not None
    assert open_turn.state is None, "its record isn't written yet"
    # The server runs it, so it doesn't wait offline; not started yet, it waits as its turn does.
    assert (facts.projection.display_status, open_turn.display_state, open_turn.runs_on_server) == (
        ThreadDisplayStatus.WAITING,
        StepDisplayState.QUEUED,
        True,
    )
