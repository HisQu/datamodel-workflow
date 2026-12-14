"""A free agent slot, or an honest wait (X-2, connector.md CN-14; built provisionally,
awaiting acceptance). A turn the host's connector has no free slot for waits in the queue,
and its record, overview and list line say since when, until the connector accepts it. A
session the connector gave up for another Thread (`evicted`) is closed on the server, so its
Thread's next turn starts `fresh` with its preamble from the log (T-5); no paid turn runs
again. A waiting or refused turn the server ends is final only after its result. Fictional
data only."""

from __future__ import annotations

import contextlib
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, TurnId
from dmw.threads import TurnState, thread_facts
from dmw.threads.domain.lifecycles import AgentSessionState
from dmw.threads.domain.thread_status import ThreadDisplayStatus, WaitKind
from dmw.threads.domain.turn_entries import (
    RecordedProblem,
    TurnFinishedPayload,
    TurnRequestedPayload,
)
from dmw.threads.protocol.connector_messages import AGENT_SESSION_EVICTION_FEATURE
from dmw.threads.protocol.turns import InputPurpose, ProviderContact, TurnOutcome
from dmw.threads.services.thread_log.log import ThreadLog
from dmw.threads.services.thread_reads.listings import listings_of
from dmw.threads.services.turns.turn_results import turn_finished_key
from tests.support import at, each
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected
from tests.threads.waiting import turn_in_state

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads import TurnRecord
    from dmw.threads.persistence.thread_records import ThreadRecord
    from dmw.threads.services.thread_log.log import AppendedEntry, EntryDraft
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
        await socket.until_handled()  # its hold-back counts from before the clock moves

        waiting = await turn_in_state(world, turn_id, TurnState.QUEUED)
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
        still = await turn_in_state(world, turn_id, TurnState.QUEUED)
        assert still.waiting_for_slot_since == since

        # A slot is free: the third offer is accepted, and the turn waits no more.
        world.clock.advance(timedelta(minutes=1))
        await world.threads.connector_hub.dispatch_thread(thread_id)
        await socket.wait_for("turn.start", count=3)
        third = at(socket.of_type("turn.start")[2], "payload")
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": at(third, "attempt")})
        running = await turn_in_state(world, turn_id, TurnState.RUNNING)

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


async def test_a_pc_that_refuses_every_session_is_asked_once_more_and_told_to_close_it(
    world: World,
) -> None:
    """The cycle of 14 Dec: a PC that still holds a session of the Thread refuses each new
    one before any provider contact. The server closes the Thread's sessions there and asks
    once more, then stops asking: the messages wait for their sender (T-5, T-6)."""
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, _FIRST_QUESTION, "refused-ask")
        for count in (1, 2):
            await socket.wait_for("turn.start", count=count)
            start = at(socket.of_type("turn.start")[count - 1], "payload")
            turn_id = str(at(start, "turn_id"))
            refusal = _problem(
                "agent_session_unavailable", turn_id, 409, "This Thread already has a live session."
            )
            socket.push(
                "turn.rejected",
                {"turn_id": turn_id, "attempt": 1, "retriable": False, "problem": refusal},
            )
            await socket.until_handled()
        closed = [
            at(close, "payload", "session_key") for close in socket.of_type("agent_session.close")
        ]

    assert len(await _requests(world, thread_id)) == 2, "asked once more, then no more"
    assert len(socket.of_type("turn.start")) == 2
    assert closed, "the PC is told to close the session it holds, not only the server's record"


async def _waiting(world: World, socket: FakeConnectorSocket, thread_id: ThreadId) -> TurnRecord:
    """The Thread's turn, back in the queue (no free slot), and free to be sent again."""
    await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    await _ask(world, thread_id, _FIRST_QUESTION, "waiting-ask")
    await socket.wait_for("turn.start")
    start = at(socket.of_type("turn.start")[0], "payload")
    _no_free_slot(socket, start)
    await socket.until_handled()  # its hold-back counts from before the clock moves
    queued = await turn_in_state(world, str(at(start, "turn_id")), TurnState.QUEUED)
    world.clock.advance(timedelta(minutes=1))
    return queued


def _before_its_result(
    monkeypatch: pytest.MonkeyPatch, turn_id: TurnId, step: Callable[[], Awaitable[object]]
) -> None:
    """Run `step` once, as the turn's result entry is about to be appended."""
    append = ThreadLog.append

    async def step_first(
        log: ThreadLog, thread: ThreadRecord, draft: EntryDraft, *, expected_last: int | None
    ) -> AppendedEntry:
        if draft.idempotency_key == turn_finished_key(turn_id):
            monkeypatch.setattr(ThreadLog, "append", append)
            await step()
        return await append(log, thread, draft, expected_last=expected_last)

    monkeypatch.setattr(ThreadLog, "append", step_first)


async def _stop() -> None:
    raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional database went away.")


async def test_a_waiting_turn_cancelled_while_its_failure_is_written_ends_as_written(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: threads.md, Turn: a turn's result is decided once, on its record, before its
    entry; the final state follows that entry. Sol (turn order, R1-3): a participant cancels a
    queued turn whose failure the server is writing (outside the turn's delivery lane, as an
    orphan's or a revoked connector's is)."""
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        queued = await _waiting(world, socket, thread_id)

        async def cancel() -> None:
            with contextlib.suppress(DmwError):  # refused or not, the failure decides
                await world.threads.conversation.cancel_turn(thread_id, queued.turn_id, world.host)

        _before_its_result(monkeypatch, queued.turn_id, cancel)
        lost = DmwError(ErrorCode.TURN_INTERRUPTED, "The fictional PC went away.")
        await world.threads.results.fail(queued, lost)
    failed = await turn_in_state(world, str(queued.turn_id), TurnState.FAILED)
    (result,) = await _results(world, thread_id)
    assert failed.finished_entry is not None
    assert (result.outcome, result.provider_contact) == (TurnOutcome.FAILED, ProviderContact.NONE)
    assert result.problem is not None
    assert result.problem.code == "turn_interrupted"


async def test_a_final_rejection_whose_result_is_not_written_is_recorded_at_startup(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: threads.md, Turn (Sol, turn order): the server stops after a final rejection,
    before its result's entry. The turn is not final without it, and startup records it."""
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await _ask(world, thread_id, _FIRST_QUESTION, "reject-ask")
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        _before_its_result(monkeypatch, TurnId.parse(turn_id), _stop)
        refusal = _problem("agent_unavailable", turn_id, 503, "No fictional agent is set up.")
        socket.push(
            "turn.rejected",
            {"turn_id": turn_id, "attempt": 1, "retriable": False, "problem": refusal},
        )
        await socket.until_handled()
    assert (await turn_in_state(world, turn_id, TurnState.DISPATCHED)).finished_entry is None
    await world.restarted().recover()
    assert (await turn_in_state(world, turn_id, TurnState.FAILED)).finished_entry is not None
    (result,) = await _results(world, thread_id)
    assert result.provider_contact is ProviderContact.NONE


async def test_a_waiting_turn_being_cancelled_is_not_sent_meanwhile(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: threads.md, Turn: a queued turn cancelled before it was sent ends `cancelled`
    with `provider_contact: none`. Sol (turn order, fix round 1): a dispatch comes between
    the cancel's decision and its entry; it sends nothing, so that holds."""
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        queued = await _waiting(world, socket, thread_id)
        dispatch = world.threads.connector_hub.dispatch_thread
        _before_its_result(monkeypatch, queued.turn_id, lambda: dispatch(thread_id))
        await world.threads.conversation.cancel_turn(thread_id, queued.turn_id, world.host)
        await socket.until_handled()
    assert len(socket.of_type("turn.start")) == 1, "not sent while it was being cancelled"
    (result,) = await _results(world, thread_id)
    assert (result.outcome, result.provider_contact) == (
        TurnOutcome.CANCELLED,
        ProviderContact.NONE,
    )


async def test_a_cancel_the_server_stopped_in_is_completed_at_startup(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: threads.md, Turn: startup completes a turn whose result was decided before a
    stop (Sol, turn order, fix round 1: a queued cancel stopped before its entry)."""
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        queued = await _waiting(world, socket, thread_id)
        _before_its_result(monkeypatch, queued.turn_id, _stop)
        with pytest.raises(DmwError):
            await world.threads.conversation.cancel_turn(thread_id, queued.turn_id, world.host)
    await world.restarted().recover()
    turn = await turn_in_state(world, str(queued.turn_id), TurnState.CANCELLED)
    assert turn.finished_entry is not None
    (result,) = await _results(world, thread_id)
    assert (result.outcome, result.provider_contact) == (
        TurnOutcome.CANCELLED,
        ProviderContact.NONE,
    )


_FICTIONAL_KEY = "sk-proj-" + "F1ct10nalKeyF1ct10nalKey"
_WORDS = f"Refused for key {_FICTIONAL_KEY}."


async def _reject_with_words(
    world: World,
    thread_id: ThreadId,
    socket: FakeConnectorSocket,
    before: Callable[[TurnId], None] = lambda _turn: None,
) -> str:
    """A final rejection as a connector of October words it: the agent's words in the details
    and again in the detail. `before` runs once the turn is sent."""
    await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    await _ask(world, thread_id, _FIRST_QUESTION, "words-ask")
    await socket.wait_for("turn.start")
    turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
    before(TurnId.parse(turn_id))
    refusal = {
        **_problem("agent_failed", turn_id, 502, f'The agent stopped. The agent said: "{_WORDS}"'),
        "details": {"reason": "error", "agent_message": _WORDS},
    }
    socket.push(
        "turn.rejected", {"turn_id": turn_id, "attempt": 1, "retriable": False, "problem": refusal}
    )
    await socket.until_handled()
    return turn_id


async def _stored_problem(world: World) -> JsonValue:
    """The result's problem as stored, before the log's read screens it again."""
    collection = world.connection.document_collection("threads_entries")
    (stored,) = await collection.find_many({"kind": "turn_finished"}, sort=(), limit=None)
    return at(stored, "payload", "problem")  # type: ignore[return-value]


async def test_a_final_rejection_enters_the_log_with_the_agent_words_screened(
    world: World,
) -> None:
    """Spec: D-4 (Johannes, 2 Dec 17:22: "Redacted and bounded (Recommended)"); Sol round 1,
    P1-3: a final rejection is screened as a finished turn's problem is."""
    thread_id = await _free_thread(world)
    async with connected(world) as socket:
        turn_id = await _reject_with_words(world, thread_id, socket)
    await turn_in_state(world, turn_id, TurnState.FAILED)
    problem = await _stored_problem(world)
    assert at(problem, "detail") == "The agent stopped."
    assert at(problem, "details", "agent_message") == "Refused for key [redacted: openai_key]."


async def test_a_result_an_earlier_server_kept_unscreened_enters_the_log_screened(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: D-4; Sol round 1, P1-3: a server before 3 Dec kept a rejection's problem as
    the connector sent it and stopped before its entry; startup writes it screened."""
    thread_id = await _free_thread(world)
    monkeypatch.setattr(RecordedProblem, "screened", lambda problem, _screening: problem)
    async with connected(world) as socket:
        turn_id = await _reject_with_words(
            world, thread_id, socket, lambda turn: _before_its_result(monkeypatch, turn, _stop)
        )
    assert (await turn_in_state(world, turn_id, TurnState.DISPATCHED)).finished_entry is None
    monkeypatch.undo()
    await world.restarted().recover()
    await turn_in_state(world, turn_id, TurnState.FAILED)
    problem = await _stored_problem(world)
    assert _FICTIONAL_KEY not in str(problem)
    assert at(problem, "detail") == "The agent stopped."
