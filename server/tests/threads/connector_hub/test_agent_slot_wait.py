"""A free agent slot, or an honest wait (X-2, connector.md CN-14; built provisionally,
awaiting acceptance). A turn the host's connector has no free slot for waits in the queue,
and its record, overview and list line say since when, until the connector accepts it. A
session the connector gave up for another Thread (`evicted`) is closed on the server, so its
Thread's next turn starts `fresh` with its preamble from the log (T-5); no paid turn runs
again. Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.ids import AgentSessionKey, TurnId
from dmw.threads import TurnState, thread_facts
from dmw.threads.domain.lifecycles import AgentSessionState
from dmw.threads.domain.thread_status import ThreadDisplayStatus, WaitKind
from dmw.threads.domain.turn_entries import TurnFinishedPayload, TurnRequestedPayload
from dmw.threads.protocol.connector_messages import AGENT_SESSION_EVICTION_FEATURE
from dmw.threads.protocol.turns import InputPurpose
from dmw.threads.services.thread_reads.listings import listings_of
from tests.support import at, each
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads.persistence.turns import TurnRecord
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_FIRST_QUESTION = "Who petitioned for the benefice in Sonstwo?"


async def _free_thread(world: World) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Ask about the fictional entry",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="slot-start",
    )
    return loaded.thread.thread_id


async def _ask(world: World, thread_id: ThreadId, text: str, key: str) -> None:
    await world.threads.conversation.append_message(
        thread_id, text=text, mentions=(), client_key=key, actor=world.host
    )


def _problem(code: str, turn_id: str, status: int, detail: str) -> dict[str, JsonValue]:
    return {
        "type": f"urn:dmw:error:{code}",
        "title": code,
        "status": status,
        "detail": detail,
        "instance": f"urn:dmw:connector-message:{turn_id}",
        "code": code,
        "request_id": turn_id,
        "details": {},
    }


def _no_free_slot(socket: FakeConnectorSocket, start: object) -> None:
    turn_id = str(at(start, "turn_id"))
    socket.push(
        "turn.rejected",
        {
            "turn_id": turn_id,
            "attempt": at(start, "attempt"),
            "retriable": True,
            "problem": _problem("connector_busy", turn_id, 503, "No free agent process slot."),
        },
    )


async def _record(world: World, turn_id: str, state: TurnState) -> TurnRecord:
    for _ in range(100):
        turn = await world.threads.storage.turns.find(TurnId.parse(turn_id))
        if turn is not None and turn.state is state:
            return turn
        await asyncio.sleep(0.02)
    pytest.fail(f"the turn never reached {state.value}")


async def _run(socket: FakeConnectorSocket, start: object) -> None:
    """The connector accepts the turn and answers it, paid (`confirmed`)."""
    turn_id = str(at(start, "turn_id"))
    socket.push("turn.accepted", {"turn_id": turn_id, "attempt": at(start, "attempt")})
    socket.push("turn.finished", {**finished_payload(turn_id), "attempt": at(start, "attempt")})
    await socket.until_handled()


async def test_a_turn_with_no_free_slot_waits_says_since_when_and_starts_once_accepted(
    world: World,
) -> None:
    thread_id = await _free_thread(world)
    features = [AGENT_SESSION_EVICTION_FEATURE]
    async with connected(world, features=features) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, _FIRST_QUESTION, "slot-ask")
        await socket.wait_for("turn.start")
        welcome = socket.of_type("connection.welcome")[0]
        assert AGENT_SESSION_EVICTION_FEATURE in each(welcome, "payload", "features")
        first = at(socket.of_type("turn.start")[0], "payload")
        turn_id = str(at(first, "turn_id"))
        before = world.clock.now()
        _no_free_slot(socket, first)

        waiting = await _record(world, turn_id, TurnState.QUEUED)
        since = waiting.waiting_for_slot_since
        assert since is not None
        assert since > before
        assert not waiting.awaiting_approval, "one reason at a time"
        facts = thread_facts(await world.threads.reads.overview(thread_id))
        assert facts.detail.open_turn is not None
        assert facts.detail.open_turn.state is TurnState.QUEUED
        thread = await world.threads.storage.threads.find(thread_id)
        assert thread is not None
        (listed,) = await listings_of(world.threads.storage, [thread])
        for projection in (facts.projection, listed.projection):
            assert projection.display_status is ThreadDisplayStatus.WAITING
            assert [(wait.kind, wait.since) for wait in projection.waits] == [
                (WaitKind.SLOT, since)
            ]

        # Still no slot when offered again: it has waited since the first refusal.
        world.clock.advance(timedelta(minutes=1))
        await world.threads.connector_hub.dispatch_thread(thread_id)
        await socket.wait_for("turn.start", count=2)
        again = at(socket.of_type("turn.start")[1], "payload")
        assert at(again, "turn_id") == turn_id
        _no_free_slot(socket, again)
        await socket.until_handled()
        still = await _record(world, turn_id, TurnState.QUEUED)
        assert still.waiting_for_slot_since == since

        # A slot is free: the third offer is accepted, and the turn waits no more.
        world.clock.advance(timedelta(minutes=1))
        await world.threads.connector_hub.dispatch_thread(thread_id)
        await socket.wait_for("turn.start", count=3)
        third = at(socket.of_type("turn.start")[2], "payload")
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": at(third, "attempt")})
        running = await _record(world, turn_id, TurnState.RUNNING)

    assert running.waiting_for_slot_since is None
    facts = thread_facts(await world.threads.reads.overview(thread_id))
    assert facts.projection.waits == []
    assert facts.projection.display_status is ThreadDisplayStatus.WORKING


async def _requests(world: World, thread_id: ThreadId) -> list[TurnRequestedPayload]:
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    return [entry.payload for entry in entries if isinstance(entry.payload, TurnRequestedPayload)]


async def _results(world: World, thread_id: ThreadId) -> list[TurnFinishedPayload]:
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    return [entry.payload for entry in entries if isinstance(entry.payload, TurnFinishedPayload)]


async def test_an_evicted_sessions_thread_continues_fresh_from_its_log(world: World) -> None:
    thread_id = await _free_thread(world)
    features = [AGENT_SESSION_EVICTION_FEATURE]
    async with connected(world, features=features) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, _FIRST_QUESTION, "evicted-ask-1")
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        assert at(first, "agent_session", "mode") == "fresh"
        key = AgentSessionKey.parse(str(at(first, "agent_session", "key")))
        await _run(socket, first)

        # The PC gave the idle session's slot to another Thread's session.
        socket.push("agent_session.closed", {"session_key": str(key), "reason": "evicted"})
        await socket.until_handled()
        session = await world.threads.storage.sessions.find(key)
        assert session is not None
        assert session.state is AgentSessionState.CLOSED

        await _ask(world, thread_id, "And who held it before him?", "evicted-ask-2")
        await socket.wait_for("turn.start", count=2)
        second = at(socket.of_type("turn.start")[1], "payload")

    assert at(second, "agent_session", "mode") == "fresh"
    assert at(second, "agent_session", "key") != str(key)
    preamble = [
        str(at(block, "text"))
        for block in each(second, "input")
        if at(block, "purpose") == InputPurpose.HISTORY_PREAMBLE.value
    ]
    assert any(_FIRST_QUESTION in text for text in preamble), "the log carries the context over"
    assert len(await _requests(world, thread_id)) == 2, "the answered turn is not asked again"


async def test_a_continue_turn_the_pc_lost_meanwhile_is_asked_again_fresh_and_unpaid(
    world: World,
) -> None:
    """The race: the Thread's next turn was requested as `continue` before the connector's
    `evicted` arrived. The connector refuses it before any provider contact, and the runner
    asks again as `fresh` (T-5); the answered first turn never runs again."""
    thread_id = await _free_thread(world)
    features = [AGENT_SESSION_EVICTION_FEATURE]
    async with connected(world, features=features) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, _FIRST_QUESTION, "race-ask-1")
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        key = str(at(first, "agent_session", "key"))
        await _run(socket, first)

        await _ask(world, thread_id, "And who held it before him?", "race-ask-2")
        await socket.wait_for("turn.start", count=2)
        second = at(socket.of_type("turn.start")[1], "payload")
        assert at(second, "agent_session") == {"mode": "continue", "key": key}
        second_id = str(at(second, "turn_id"))
        socket.push("agent_session.closed", {"session_key": key, "reason": "evicted"})
        socket.push(
            "turn.rejected",
            {
                "turn_id": second_id,
                "attempt": at(second, "attempt"),
                "retriable": False,
                "problem": _problem(
                    "agent_session_unavailable",
                    second_id,
                    409,
                    "This PC no longer has that agent session.",
                ),
            },
        )
        await socket.wait_for("turn.start", count=3)
        third = at(socket.of_type("turn.start")[2], "payload")

    assert at(third, "agent_session", "mode") == "fresh"
    assert at(third, "turn_id") != second_id
    requests = await _requests(world, thread_id)
    assert len(requests) == 3, "the first answer stands; only the refused turn is asked again"
    results = await _results(world, thread_id)
    assert [result.provider_contact.value for result in results] == ["confirmed", "none"]
