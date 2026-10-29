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
    AgentSignInStart,
    CloseCode,
    PageOpening,
    PageSection,
    PcRequestUnanswered,
    ThreadState,
    TurnState,
)
from dmw.threads.connector_hub import pc_requests
from dmw.threads.domain.capability_basis import CapabilitySource, RequirementOutcome
from dmw.threads.domain.lifecycles import StepProgressState
from dmw.threads.domain.turn_entries import TurnFinishedPayload, TurnRequestedPayload
from dmw.threads.protocol.agent_sign_in_messages import AGENT_SIGN_IN_FEATURE
from dmw.threads.protocol.codec import turn_input_digest
from dmw.threads.protocol.page_messages import PAGES_FEATURE
from dmw.threads.protocol.turns import InputBlock, TurnKind
from tests.support import at, each
from tests.threads.fictional_threads import capability_report, finished_payload
from tests.threads.hub_support import connected
from tests.threads.support import FakeConnectorSocket

if TYPE_CHECKING:
    from pydantic import JsonValue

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


async def test_a_page_opens_on_the_named_connector_and_its_answer_comes_back(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """F85: the web app asks one connected PC to open its page; the connector's own answer
    is returned, and a connector that can't be asked or doesn't answer says so."""
    hub = world.threads.connector_hub
    with pytest.raises(DmwError) as offline:
        await hub.open_page(world.connector_id, PageSection.AGENTS)
    assert offline.value.code is ErrorCode.CONNECTOR_OFFLINE
    async with connected(world) as older:
        assert await hub.open_page(world.connector_id, PageSection.AGENTS) is (
            PcRequestUnanswered.UPDATE_NEEDED
        )
    assert older.of_type("page.open") == [], "a connector without pages/1 is never asked"
    async with connected(world, features=[PAGES_FEATURE]) as socket:
        asking = asyncio.create_task(hub.open_page(world.connector_id, PageSection.APPROVALS))
        await socket.wait_for("page.open")
        request = socket.of_type("page.open")[0]
        assert at(request, "payload") == {"section": "approvals"}
        socket.push("page.opened", {"outcome": "opened"}, in_reply_to=str(request["message_id"]))
        assert await asking is PageOpening.OPENED
        monkeypatch.setattr(pc_requests, "PC_REQUEST_ANSWER_SECONDS", 0.05)
        assert await hub.open_page(world.connector_id, PageSection.AGENTS) is (
            PcRequestUnanswered.NO_ANSWER
        )
        late = socket.of_type("page.open")[1]
        socket.push("page.opened", {"outcome": "opened"}, in_reply_to=str(late["message_id"]))
        await socket.until_handled()
        assert socket.of_type("error") == [], "a late answer is dropped quietly"


async def test_an_agent_sign_in_starts_on_the_named_connector_and_its_answer_comes_back(
    world: World,
) -> None:
    """F122: the web app asks one connected PC to start one agent's own login there; the
    connector's answer is returned, and one that can't be asked is never sent the request,
    so its page stays the way to sign in."""
    hub = world.threads.connector_hub
    with pytest.raises(DmwError) as offline:
        await hub.start_agent_sign_in(world.connector_id, "fake-agent")
    assert offline.value.code is ErrorCode.CONNECTOR_OFFLINE
    async with connected(world, features=[PAGES_FEATURE]) as older:
        assert await hub.start_agent_sign_in(world.connector_id, "fake-agent") is (
            PcRequestUnanswered.UPDATE_NEEDED
        )
    assert older.of_type("agent_sign_in.start") == []
    async with connected(world, features=[PAGES_FEATURE, AGENT_SIGN_IN_FEATURE]) as socket:
        asking = asyncio.create_task(hub.start_agent_sign_in(world.connector_id, "fake-agent"))
        await socket.wait_for("agent_sign_in.start")
        request = socket.of_type("agent_sign_in.start")[0]
        assert at(request, "payload") == {"agent_id": "fake-agent"}
        socket.push(
            "agent_sign_in.started",
            {"outcome": "already_open"},
            in_reply_to=str(request["message_id"]),
        )
        assert await asking is AgentSignInStart.ALREADY_OPEN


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
