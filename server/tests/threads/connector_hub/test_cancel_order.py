"""Spec: threads.md, Turn and T-11; the turn-status design Johannes accepted on 1 Nov
(docs/sources/johannes-intent-2026-10-26.md, about 23:15), its per-turn delivery lane (Q-3).
A `turn.cancel` never overtakes the `turn.start` its turn's record granted before it, and a
connector's `unknown` answer proves a turn never started only when it answers the cancel
this connection sent. Fictional data only."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import TurnId, generate_uuid7
from dmw.threads import TurnState
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from tests.support import at
from tests.threads.connector_hub.test_agent_slot_wait import (
    _FIRST_QUESTION,
    _ask,
    _free_thread,
    _results,
)
from tests.threads.hub_support import connected
from tests.threads.waiting import turn_in_state

if TYPE_CHECKING:
    from dmw.threads import TurnRecord
    from dmw.threads.ports import IssuedSessionToken
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_UNWAITED_CANCEL_SECONDS = 0.5
"""Long enough for a cancel that does not wait for the send to finish first."""


def _frames(socket: FakeConnectorSocket, turn_id: str) -> list[object]:
    return [
        message["type"]
        for message in socket.sent
        if message["type"] in {"turn.start", "turn.cancel"}
        and at(message, "payload", "turn_id") == turn_id
    ]


async def test_a_cancel_made_during_a_send_follows_its_turn_start(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The inherited case: a participant cancels after the record granted the turn's start
    and before its frame went out (here, while its session's token is issued)."""
    thread_id = await _free_thread(world)
    issue = world.tokens.issue
    cancels: list[asyncio.Task[TurnRecord]] = []

    async def cancel_meanwhile(**facts: object) -> IssuedSessionToken:
        monkeypatch.setattr(world.tokens, "issue", issue)
        thread = await world.threads.storage.threads.find(thread_id)
        assert thread is not None
        assert thread.open_turn_id is not None
        cancel = world.threads.conversation.cancel_turn(
            thread_id, TurnId(thread.open_turn_id), world.host
        )
        cancels.append(asyncio.create_task(cancel))
        await asyncio.wait(cancels, timeout=_UNWAITED_CANCEL_SECONDS)
        return await issue(**facts)  # type: ignore[arg-type]  # the issuer's own keywords

    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        monkeypatch.setattr(world.tokens, "issue", cancel_meanwhile)
        await _ask(world, thread_id, _FIRST_QUESTION, "order-ask")
        (cancelled,) = await asyncio.gather(*cancels)
        await socket.wait_for("turn.cancel")
        turn_id = str(cancelled.turn_id)
        assert _frames(socket, turn_id) == ["turn.start", "turn.cancel"]
    assert cancelled.state is TurnState.CANCELLING


async def test_only_an_unknown_answer_to_this_connections_cancel_ends_the_turn_unsent(
    world: World,
) -> None:
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, _FIRST_QUESTION, "unknown-ask")
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        await world.threads.conversation.cancel_turn(thread_id, TurnId.parse(turn_id), world.host)
        await socket.wait_for("turn.cancel")

        unknown = {"turn_id": turn_id, "state": "unknown"}
        socket.push("turn.cancel.ack", unknown, in_reply_to=str(generate_uuid7()))
        await socket.until_handled()
        assert (await turn_in_state(world, turn_id, TurnState.CANCELLING)).finished_entry is None

        socket.push("turn.cancel.ack", unknown)  # the answer to the cancel sent
        cancelled = await turn_in_state(world, turn_id, TurnState.CANCELLED)
    assert cancelled.finished_entry is not None
    (result,) = await _results(world, thread_id)
    assert (result.outcome, result.provider_contact) == (
        TurnOutcome.CANCELLED,
        ProviderContact.NONE,
    )
