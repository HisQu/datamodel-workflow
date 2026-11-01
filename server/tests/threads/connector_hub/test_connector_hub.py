"""The connector hub (connector-protocol.md; threads.md T-8, T-11): a turn runs once, its
result is accepted exactly once however often it arrives, a restart never repeats a paid
call, and revocation ends the connection and the tokens."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ConnectorRevoked
from dmw.kernel.ids import ConnectorId, TurnId, UserId
from dmw.threads import (
    CloseCode,
    RouteUnavailability,
    ThreadState,
    TurnState,
    thread_facts,
)
from dmw.threads.domain.capability_basis import CapabilitySource, RequirementOutcome
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import TurnFinishedPayload, TurnRequestedPayload
from dmw.threads.events import ThreadStateChanged
from dmw.threads.protocol.codec import turn_input_digest
from dmw.threads.protocol.turns import InputBlock, ProviderContact, TurnKind
from tests.support import at, each
from tests.threads.fictional_threads import capability_report, finished_payload
from tests.threads.hub_support import connected
from tests.threads.services.mcp_calls.run_tool_support import reached
from tests.threads.support import FakeConnectorSocket

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads import LoadedThread, ThreadsModule
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _workflow_thread(world: World) -> LoadedThread:
    return await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate the fictional entry",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )


async def _turn_state(threads: ThreadsModule, turn_id: str) -> TurnState:
    turn = await threads.storage.turns.find(TurnId.parse(turn_id))
    assert turn is not None
    return turn.state


async def _kinds(threads: ThreadsModule, loaded: LoadedThread) -> list[str]:
    entries = await threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    return [entry.kind.value for entry in entries]


async def test_a_step_runs_once_and_its_result_is_accepted_exactly_once(world: World) -> None:
    loaded = await _workflow_thread(world)
    assert loaded.view.open_turn is None, "no connector attached: the step waits"

    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        blocks = [InputBlock.model_validate(block) for block in each(start, "input")]
        assert at(start, "input_digest") == turn_input_digest(blocks)
        assert at(start, "kind") == "step"
        assert at(start, "step_key") == "annotate"
        assert at(start, "agent_session", "mode") == "isolated"
        assert at(start, "mcp") is not None, "an isolated session gets its scoped token"
        prompt = blocks[0].text
        assert "[head] Ortwin Fabelmann" in prompt, "numbered segments of the subject"
        assert "Examples: Ortwin Fabelmann" in prompt, "examples matching the subject"
        turn_id = str(at(start, "turn_id"))

        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        await asyncio.sleep(0.2)
        assert await _turn_state(world.threads, turn_id) is TurnState.RUNNING

        socket.push("turn.finished", finished_payload(turn_id))
        socket.push("turn.finished", finished_payload(turn_id))
        await socket.wait_for("turn.finished.ack", count=2)

    acks = socket.of_type("turn.finished.ack")
    assert len({at(ack, "payload", "entry_number") for ack in acks}) == 1
    kinds = await _kinds(world.threads, loaded)
    assert kinds.count("turn_requested") == 1
    assert kinds.count("turn_finished") == 1
    view = (await world.threads.reads.overview(loaded.thread.thread_id)).loaded.view
    assert view.step_progress["annotate"].state is StepProgressState.DONE
    assert await _turn_state(world.threads, turn_id) is TurnState.COMPLETED
    assert len(socket.of_type("turn.start")) == 1


async def test_a_requested_turn_records_the_capability_facts_it_was_matched_on(
    world: World,
) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
    requested = next(
        entry.payload
        for entry in await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        if isinstance(entry.payload, TurnRequestedPayload)
    )
    basis = requested.capabilities
    assert basis is not None
    assert basis.overrides_used == ()
    assert basis.installation_overrides_file is False
    by_key = {requirement.capability: requirement for requirement in basis.requirements}
    assert set(by_key) == {"text", "tools", "context_tokens"}
    assert all(requirement.outcome is RequirementOutcome.MET for requirement in basis.requirements)
    assert (by_key["tools"].source, by_key["tools"].evidence) == (
        CapabilitySource.REPORTED,
        "acp initialize: tools",
    )
    context = by_key["context_tokens"]
    assert (context.at_least, context.value, context.source) == (
        32000,
        200_000,
        CapabilitySource.OVERRIDE_HOST,
    )
    start = at(socket.of_type("turn.start")[0], "payload")
    assert isinstance(start, dict)
    assert "capabilities" not in start, "the basis is the server's record, not the connector's"


def _with_context_tokens(value: int | None) -> dict[str, JsonValue]:
    """The fictional report with no context fact (`None`), or the host's `value`."""
    report = capability_report()
    facts = report["facts"]
    assert isinstance(facts, list)
    kept: list[JsonValue] = [
        fact for fact in facts if not (isinstance(fact, dict) and fact["key"] == "context_tokens")
    ]
    if value is not None:
        context = next(f for f in facts if isinstance(f, dict) and f["key"] == "context_tokens")
        assert isinstance(context, dict)
        kept.append({**context, "value": value})
    report["facts"] = kept
    return report


async def _ask_without_workflow(
    world: World, report: dict[str, JsonValue]
) -> tuple[LoadedThread, list[dict[str, JsonValue]]]:
    """A Workflow-less Thread asked one question, and the `turn.start` messages it caused."""
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Ask about the fictional entry",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="reply-start",
    )
    async with connected(world, report=report) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await world.threads.conversation.append_message(
            loaded.thread.thread_id,
            text="Who petitioned for the benefice in Sonstwo?",
            mentions=(),
            client_key="reply-ask",
            actor=world.host,
        )
        await asyncio.sleep(1.0)
    return loaded, socket.of_type("turn.start")


async def test_a_reply_requires_the_window_its_input_fills_and_warns_when_unknown(
    world: World,
) -> None:
    """Built provisionally, awaiting acceptance: D17's warning applied to replies."""
    loaded, starts = await _ask_without_workflow(world, _with_context_tokens(None))
    assert len(starts) == 1, "an unknown context size warns: the reply runs"
    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    requested = next(e.payload for e in entries if isinstance(e.payload, TurnRequestedPayload))
    assert requested.capabilities is not None
    context = next(
        r for r in requested.capabilities.requirements if r.capability == "context_tokens"
    )
    assert context.outcome is RequirementOutcome.UNKNOWN
    assert context.at_least is not None
    text_length = sum(len(block.text) for block in requested.input)
    assert 0 < context.at_least <= text_length, "an estimate from the prepared input"


async def test_a_live_threads_facts_say_why_its_route_cant_run_as_its_report_changes(
    world: World,
) -> None:
    """CP-11, SOT-06a: a Thread's facts carry C's answer for its replies' route, so the
    composer says when the host's connector can't answer; a changed report tells followers."""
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


async def test_a_reply_whose_input_exceeds_a_known_window_is_not_started(world: World) -> None:
    _, starts = await _ask_without_workflow(world, _with_context_tokens(1))
    assert starts == [], "a known window too small blocks, as for steps"


async def test_a_participants_request_never_runs_on_the_hosts_pc(world: World) -> None:
    """R2 (FR-THREAD-4/7 as amended; built provisionally, awaiting acceptance): on the host's
    PC connector a participant's message waits for their own agent and can't be run there;
    the host's own message runs as the host's turn, covering only it."""
    colleague = UserId.generate()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Ask about the fictional entry",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="r2-start",
    )
    thread_id = loaded.thread.thread_id
    conversation = world.threads.conversation
    async with connected(world, report=capability_report()) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        theirs = await conversation.append_message(
            thread_id,
            text="Please summarise the entry.",
            mentions=(),
            client_key="r2-theirs",
            actor=colleague,
        )
        with pytest.raises(DmwError) as refused:
            await conversation.request_turn(
                thread_id,
                turn_kind=TurnKind.REPLY,
                step_key=None,
                step=None,
                input_entries={},
                client_key="r2-run",
                actor=colleague,
            )
        assert refused.value.code is ErrorCode.PERMISSION_DENIED
        assert (await world.threads.reads.overview(thread_id)).waiting_for_sender == (
            theirs.number,
        )
        own = await conversation.append_message(
            thread_id, text="Who petitioned?", mentions=(), client_key="r2-own", actor=world.host
        )
        await asyncio.sleep(1.0)
    assert len(socket.of_type("turn.start")) == 1
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    (requested,) = [e.payload for e in entries if isinstance(e.payload, TurnRequestedPayload)]
    assert requested.covers == (own.number,)
    assert requested.requested_by == str(world.host)


async def test_a_refresh_reaches_the_connected_connector_only(world: World) -> None:
    hub = world.threads.connector_hub
    assert not await hub.push_capabilities_refresh(world.connector_id, None), "not connected"
    async with connected(world) as socket:
        assert await hub.push_capabilities_refresh(world.connector_id, "fake-agent")
        await socket.wait_for("capabilities.refresh")
    assert at(socket.of_type("capabilities.refresh")[0], "payload") == {"agent_id": "fake-agent"}


async def test_a_requirement_no_fact_states_warns_and_the_turn_still_runs(world: World) -> None:
    """D17: a fresh PC whose agent has not stated its context window yet goes live."""
    report = capability_report()
    facts = report["facts"]
    assert isinstance(facts, list)
    report["facts"] = [
        fact for fact in facts if not (isinstance(fact, dict) and fact["key"] == "context_tokens")
    ]
    loaded = await _workflow_thread(world)
    async with connected(world, report=report) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
    requested = next(
        entry.payload
        for entry in await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        if isinstance(entry.payload, TurnRequestedPayload)
    )
    assert requested.capabilities is not None
    context = next(
        requirement
        for requirement in requested.capabilities.requirements
        if requirement.capability == "context_tokens"
    )
    assert (context.outcome, context.value, context.source) == (
        RequirementOutcome.UNKNOWN,
        None,
        None,
    )


async def test_a_result_after_a_reconnect_is_accepted_once(world: World) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as first:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await first.wait_for("turn.start")
        turn_id = str(at(first.of_type("turn.start")[0], "payload", "turn_id"))
        first.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        await asyncio.sleep(0.2)

    async with connected(
        world,
        running_turns=[{"turn_id": turn_id, "state": "finishing"}],
        pending_results=[turn_id],
    ) as second:
        assert await _turn_state(world.threads, turn_id) is TurnState.RUNNING
        second.push("turn.finished", finished_payload(turn_id))
        await second.wait_for("turn.finished.ack")
        second.push("turn.finished", finished_payload(turn_id))
        await second.wait_for("turn.finished.ack", count=2)
        assert not second.of_type("turn.start"), "nothing is sent again"

    kinds = await _kinds(world.threads, loaded)
    assert kinds.count("turn_finished") == 1


async def test_a_result_before_its_acceptance_counts_as_accepted(world: World) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        socket.push("turn.finished", finished_payload(turn_id))
        await socket.wait_for("turn.finished.ack")

    assert await _turn_state(world.threads, turn_id) is TurnState.COMPLETED


async def test_a_result_written_after_an_acceptance_won_the_race_ends_the_record(
    world: World,
) -> None:
    """Spec: threads.md, Turn: the final state follows the `turn_finished` entry, the commit
    point. Sol (SOT-01b round 2): the server read the turn `dispatched` to fail it, and the
    connector's acceptance moved it first; the record still reaches the entry's outcome."""
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        read = await world.threads.storage.turns.find(await reached(world, start, "dispatched"))
        assert read is not None
        assert read.state is TurnState.DISPATCHED
        socket.push("turn.accepted", {"turn_id": str(read.turn_id), "attempt": 1})
        await reached(world, start)
        assert await _turn_state(world.threads, str(read.turn_id)) is TurnState.RUNNING
        lost = DmwError(ErrorCode.TURN_INTERRUPTED, "The fictional PC went away.")
        entry = await world.threads.results.fail(read, lost, provider_contact=ProviderContact.NONE)

    turn = await world.threads.storage.turns.find(read.turn_id)
    assert turn is not None
    assert (turn.state, turn.finished_entry) == (TurnState.FAILED, entry)


async def test_no_paid_call_is_repeated_after_a_server_restart_mid_turn(world: World) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        await asyncio.sleep(0.2)

    restarted = world.restarted()
    await restarted.recover()
    world.threads = restarted
    # The connector restarted too: its journal has no running turn and no pending result.
    async with connected(world) as socket:
        await asyncio.sleep(0.3)
        assert not socket.of_type("turn.start"), "the turn is never sent again"

    finished = [
        entry.payload
        for entry in await restarted.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        if isinstance(entry.payload, TurnFinishedPayload)
    ]
    assert len(finished) == 1
    assert finished[0].provider_contact.value == "possible"
    assert finished[0].problem is not None
    assert finished[0].problem.code == "turn_interrupted"
    kinds = await _kinds(restarted, loaded)
    assert kinds.count("turn_requested") == 1, "a participant may rerun; the server does not"
    view = (await restarted.reads.overview(loaded.thread.thread_id)).loaded.view
    assert view.step_progress["annotate"].state is StepProgressState.FAILED


async def test_a_dispatched_turn_is_sent_again_with_the_same_id_after_a_restart(
    world: World,
) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")

    restarted = world.restarted()
    await restarted.recover()
    world.threads = restarted
    async with connected(world) as socket:
        await socket.wait_for("turn.start")
        again = at(socket.of_type("turn.start")[0], "payload")

    assert at(again, "turn_id") == at(first, "turn_id")
    assert at(again, "attempt") == at(first, "attempt") == 1
    assert at(again, "input_digest") == at(first, "input_digest")
    requested = [
        entry
        for entry in await restarted.reads.entries(loaded.thread.thread_id, after=0, limit=200)
        if isinstance(entry.payload, TurnRequestedPayload)
    ]
    assert len(requested) == 1


async def test_revocation_closes_the_connection_saves_threads_and_revokes_tokens(
    world: World,
) -> None:
    loaded = await _workflow_thread(world)
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        world.identity.revoked.add(world.connector_id)
        await world.events.publish(
            ConnectorRevoked(connector_id=world.connector_id, user_id=world.host)
        )
        await socket.wait_for("connector.revoked")
        assert socket.closed_with is CloseCode.REVOKED

    assert world.connector_id in world.tokens.revoked_connectors
    overview = await world.threads.reads.overview(loaded.thread.thread_id)
    assert overview.loaded.view.state is ThreadState.SAVED
    assert overview.loaded.view.open_turn is None, "its turn failed; nothing reruns"
    assert not world.threads.presence.is_online(world.connector_id)

    refused = FakeConnectorSocket()
    serving = asyncio.create_task(world.threads.connector_hub.serve(refused))
    await refused.wait_for("auth.challenge")
    refused.push(
        "auth.response",
        {
            "connector_id": str(world.connector_id),
            "signature": "valid-fictional-signature",
            "connector_version": "0.0.1-fictional",
            "protocol_versions": [1],
            "features": [],
        },
    )
    await asyncio.wait_for(serving, 5)
    assert refused.closed_with is CloseCode.REVOKED


async def test_bad_signatures_are_refused_and_a_second_connection_replaces_the_first(
    world: World,
) -> None:
    stranger = FakeConnectorSocket()
    serving = asyncio.create_task(world.threads.connector_hub.serve(stranger))
    await stranger.wait_for("auth.challenge")
    stranger.push(
        "auth.response",
        {
            "connector_id": str(ConnectorId.generate()),
            "signature": "made-up",
            "connector_version": "0.0.1-fictional",
            "protocol_versions": [1],
            "features": [],
        },
    )
    await asyncio.wait_for(serving, 5)
    assert stranger.of_type("connection.rejected")
    assert stranger.closed_with is CloseCode.AUTHENTICATION

    async with connected(world) as first, connected(world) as second:
        await first.wait_for("connection.closing")
        assert first.closed_with is CloseCode.REPLACED
        assert second.closed_with is None
        assert world.threads.presence.is_online(world.connector_id)


async def test_unreadable_frames_close_and_unknown_types_do_not(world: World) -> None:
    async with connected(world) as socket:
        socket.push("turn.mystery", {})
        await socket.wait_for("error")
        assert socket.closed_with is None
        socket.push_binary()
        await asyncio.sleep(0.2)
        assert socket.closed_with is CloseCode.UNREADABLE
