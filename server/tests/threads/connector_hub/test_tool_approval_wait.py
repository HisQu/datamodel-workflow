"""A tool step whose version the host's PC has not approved waits, not fails (TR-B1-01):
the connector's retriable `tool_consent_required` puts the turn back in the queue, its record
and the Thread's overview say it waits for the approval, the Thread may still be snoozed, and
the same turn is sent again until the connector accepts it once approved, which wakes the
snooze as work starting does. The host may answer in the Thread; the server relays the answer
to the connector, which decides (connector.md TA-6). Fictional data only."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.api.mcp.tools.item_tools import RunTool, RunToolInput
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, TurnId, UserId, generate_uuid7
from dmw.kernel.refs import VersionRef
from dmw.threads import thread_facts
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.placements import PlacementEvent, PlacementState
from dmw.threads.domain.thread_status import StepDisplayState, ThreadDisplayStatus, WaitKind
from dmw.threads.protocol.tool_approval_messages import (
    TOOL_APPROVALS_FEATURE,
    ToolApprovalChoice,
    ToolApprovalOutcome,
)
from dmw.threads.protocol.tool_turns import TOOL_RUNS_IN_TURN_FEATURE as TOOL_RUNS_IN_TURN
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome
from dmw.threads.services.turns.turn_results import TurnResults
from tests.support import at
from tests.threads.fictional_threads import capability_report
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, expand_tool, tool_step, use, workflow
from tests.threads.services.mcp_calls.run_tool_support import (
    nth_turn_start,
    reached,
    tool_context,
    tool_thread,
    units,
)

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.status_projection import ThreadProjection
    from dmw.threads.persistence.turns import TurnRecord
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.fixture
def world(processes_world: World) -> World:
    return processes_world


async def _tool_thread(world: World) -> ThreadId:
    proposal = Proposal(world)
    tool = await proposal.add(expand_tool())
    step = await proposal.add(tool_step(tool))
    pipeline = await proposal.add(workflow([use("expand", step)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Expand a fictional entry",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings().model_copy(update={"route": None}),
        actor=world.host,
        client_key="start-awaiting-approval",
    )
    return loaded.thread.thread_id


def _not_approved(
    socket: FakeConnectorSocket, start: object, pending: dict[str, object] | None = None
) -> None:
    turn_id = str(at(start, "turn_id"))
    socket.push(
        "turn.rejected",
        {
            **({} if pending is None else {"pending_approval": pending}),
            "turn_id": turn_id,
            "attempt": at(start, "attempt"),
            "retriable": True,
            "problem": {
                "type": "urn:dmw:error:tool_consent_required",
                "title": "Approve this tool on the host's PC",
                "status": 403,
                "detail": "This fictional tool version has not run on this PC before.",
                "instance": f"urn:dmw:connector-message:{turn_id}",
                "code": "tool_consent_required",
                "request_id": turn_id,
                "details": {},
            },
        },
    )


async def _record(world: World, start: object, state: TurnState) -> TurnRecord:
    turn_id = TurnId.parse(str(at(start, "turn_id")))
    for _ in range(100):
        turn = await world.threads.storage.turns.find(turn_id)
        if turn is not None and turn.state is state:
            return turn
        await asyncio.sleep(0.02)
    pytest.fail(f"the turn never reached {state.value}")


async def _placement(world: World, thread_id: ThreadId, state: PlacementState) -> PlacementState:
    """The host's placement of the Thread once it is `state`, or as it stays."""
    placement = await world.threads.storage.placements.find(world.host, thread_id)
    for _ in range(100):
        if placement.state is state:
            break
        await asyncio.sleep(0.02)
        placement = await world.threads.storage.placements.find(world.host, thread_id)
    return placement.state


async def test_a_result_ends_the_approval_wait_before_its_record_is_final(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Spec: W-22 (Sol rounds 1 and 2, S1): a result entry closes its turn before the turn's
    record is final, and readers may read the Thread in between: the overview waits for no
    approval then, as the fold no longer lists the turn; a list line read then may, from the
    record, so the record's end is announced with a newer revision."""
    thread_id = await _tool_thread(world)
    without_llms = {**capability_report(), "agents": [], "api_routes": []}
    shown: list[ThreadProjection] = []
    finish = TurnResults.finish_record

    async def read_first(
        results: TurnResults, turn: TurnRecord, outcome: TurnOutcome, entry: int
    ) -> None:
        shown.append(thread_facts(await world.threads.reads.overview(thread_id)).projection)
        # Another task projects the result meanwhile, as a retried turn request does.
        await world.threads.runner.refresh(thread_id)
        listed = await world.threads.reads.listing(thread_id)
        assert listed is not None
        shown.append(listed.projection)
        await finish(results, turn, outcome, entry)

    async with connected(world, features=[TOOL_RUNS], report=without_llms) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        _not_approved(socket, first)
        waiting = await _record(world, first, TurnState.QUEUED)
        monkeypatch.setattr(TurnResults, "finish_record", read_first)
        lost = DmwError(ErrorCode.TURN_INTERRUPTED, "The fictional PC went away.")
        await world.threads.results.fail(waiting, lost, provider_contact=ProviderContact.NONE)
        # Still connected: its leaving would move the revision too.
        after = await world.threads.reads.listing(thread_id)

    overview, between = shown[:2]
    assert overview.waits == []
    assert overview.display_status is not ThreadDisplayStatus.APPROVAL
    assert after is not None
    assert after.projection.waits == []
    assert after.projection.revision > between.revision, "a line read in between is older"


async def test_a_tool_waiting_for_approval_waits_and_runs_once_the_pc_accepts_it(
    world: World,
) -> None:
    thread_id = await _tool_thread(world)
    without_llms = {**capability_report(), "agents": [], "api_routes": []}
    async with connected(world, features=[TOOL_RUNS], report=without_llms) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        _not_approved(socket, first)

        waiting = await _record(world, first, TurnState.QUEUED)
        assert waiting.awaiting_approval
        facts = thread_facts(await world.threads.reads.overview(thread_id))
        assert facts.detail.open_turn is not None
        assert facts.detail.open_turn.state is TurnState.QUEUED
        assert facts.projection.display_status is ThreadDisplayStatus.APPROVAL
        assert [wait.kind for wait in facts.projection.waits] == [WaitKind.APPROVAL]
        thread = await world.threads.storage.threads.find(thread_id)
        assert thread is not None
        snoozed = await world.threads.placements.place(
            world.host,
            thread,
            PlacementEvent.SNOOZE,
            snoozed_until=world.clock.now() + timedelta(hours=1),
        )
        assert snoozed.state is PlacementState.SNOOZED, "waiting for an approval is not work"

        # The owner approves it on the PC; the server sends the same turn again.
        world.clock.advance(timedelta(minutes=1))
        await world.threads.connector_hub.dispatch_thread(thread_id)
        await socket.wait_for("turn.start", count=2)
        again = at(socket.of_type("turn.start")[1], "payload")
        assert at(again, "turn_id") == at(first, "turn_id")
        socket.push(
            "turn.accepted", {"turn_id": at(again, "turn_id"), "attempt": at(again, "attempt")}
        )
        running = await _record(world, again, TurnState.RUNNING)
        woke = await _placement(world, thread_id, PlacementState.WOKE)

    assert not running.awaiting_approval
    assert woke is PlacementState.WOKE, "work starting once approved wakes the snooze (F44)"
    log = (await world.threads.runner.load(thread_id)).view
    assert log.step_progress["expand"].state.value == "in_progress", "the step never failed"


def _pending_approval(start: object, request_id: str) -> dict[str, object]:
    """The request the fictional connector reports, as `tool_approvals/1` does (TA-6)."""
    tool = at(at(start, "tool"), "tool")
    return {
        "request_id": request_id,
        "input_digest": at(start, "input_digest"),
        "expires_at": "2026-10-29T14:12:00.000Z",
        "web_app_answers": "accepted",
        "tool": {
            "tool_ref": at(tool, "ref"),
            "tool_name": at(tool, "name"),
            "description": "Expands the abbreviations of a fictional entry.",
            "runtime": "node",
            "requires_python": None,
            "dependencies": [],
            "author": "Fictional author",
            "reviewers": ["Fictional curator"],
            "provenance_known": True,
            "model_use": "none",
            "model": None,
            "limits": None,
            "input_kinds": ["text_units"],
            "workspace_files": [],
            "reads_sources": False,
        },
    }


async def test_the_host_answers_the_waiting_tool_in_the_thread_and_the_pc_records_it(
    world: World,
) -> None:
    """TA-6: the waiting request the connector reports shows with the open turn; the host's
    answer is relayed to that connector, bound to the request, and once the connector
    recorded it the turn is sent again at once. Nobody else answers, a stale request is not
    sent on, and the server keeps no answer of its own."""
    thread_id = await _tool_thread(world)
    without_llms = {**capability_report(), "agents": [], "api_routes": []}
    request_id = str(generate_uuid7())
    features = [TOOL_RUNS, TOOL_APPROVALS_FEATURE]
    async with connected(world, features=features, report=without_llms) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        first = at(socket.of_type("turn.start")[0], "payload")
        _not_approved(socket, first, pending=_pending_approval(first, request_id))
        waiting = await _record(world, first, TurnState.QUEUED)
        assert waiting.pending_approval is not None
        assert waiting.pending_approval.request_id == request_id
        overview = await world.threads.reads.overview(thread_id)
        assert [wait.approval for wait in thread_facts(overview).projection.waits] == [
            waiting.pending_approval
        ]

        turn_id = TurnId.parse(str(at(first, "turn_id")))
        answers = world.threads.tool_approvals
        with pytest.raises(DmwError) as stranger:
            await answers.answer(
                thread_id,
                turn_id,
                request_id=request_id,
                choice=ToolApprovalChoice.APPROVED,
                actor=UserId(generate_uuid7()),
            )
        assert stranger.value.code is ErrorCode.PERMISSION_DENIED
        stale = await answers.answer(
            thread_id,
            turn_id,
            request_id=str(generate_uuid7()),
            choice=ToolApprovalChoice.APPROVED,
            actor=world.host,
        )
        assert stale is ToolApprovalOutcome.NOT_PENDING
        assert socket.of_type("tool_approval.answer") == [], "a stale request is not sent on"

        answering = asyncio.create_task(
            answers.answer(
                thread_id,
                turn_id,
                request_id=request_id,
                choice=ToolApprovalChoice.APPROVED,
                actor=world.host,
            )
        )
        await socket.wait_for("tool_approval.answer")
        relayed = socket.of_type("tool_approval.answer")[0]
        assert at(relayed, "payload") == {
            "request_id": request_id,
            "turn_id": str(turn_id),
            "tool_ref": at(at(at(first, "tool"), "tool"), "ref"),
            "input_digest": at(first, "input_digest"),
            "answer": "approved",
            "answered_by": str(world.host),
        }
        socket.push(
            "tool_approval.answered",
            {"outcome": "recorded"},
            in_reply_to=str(relayed["message_id"]),
        )
        assert await answering is ToolApprovalOutcome.RECORDED
        # Sent again now, not after the retry pause: the clock has not moved.
        await socket.wait_for("turn.start", count=2)
        again = at(socket.of_type("turn.start")[1], "payload")
        socket.push(
            "turn.accepted", {"turn_id": at(again, "turn_id"), "attempt": at(again, "attempt")}
        )
        running = await _record(world, again, TurnState.RUNNING)

    assert running.pending_approval is None
    assert not running.awaiting_approval


@pytest.mark.parametrize("waits_for_approval", [False, True])
async def test_a_tool_run_its_agent_asked_for_shows_its_waiting_request_too(
    world: World,
    *,
    waits_for_approval: bool,
) -> None:
    """TA-6 (Sol r1 S2): an agent's `run_tool` run waits for approval as its own turn, beside
    the open agent turn; the Thread lists it with the request, so the host answers it there
    as well."""
    loaded, tool, _other = await tool_thread(world, start="automatic")
    other_thread_id = await _tool_thread(world)
    request_id = str(generate_uuid7())
    async with connected(
        world, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN, TOOL_APPROVALS_FEATURE]
    ) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        agent_start = await nth_turn_start(socket, 1)
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        agent_turn = await reached(world, agent_start)
        context = await tool_context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        call = asyncio.create_task(
            RunTool().run(
                context, RunToolInput(tool=tool, inputs={"units": units(world, "Br. Ortwin")})
            )
        )
        run_start = await nth_turn_start(socket, 2)
        if waits_for_approval:
            _not_approved(socket, run_start, pending=_pending_approval(run_start, request_id))
        else:
            socket.push("turn.accepted", {"turn_id": at(run_start, "turn_id"), "attempt": 1})
        waiting = await _record(
            world, run_start, TurnState.QUEUED if waits_for_approval else TurnState.RUNNING
        )
        overview = await world.threads.reads.overview(loaded.thread.thread_id)
        # Spec: PK-11 / Q-61: the list includes agent-called approvals, and no approvals
        # when none wait; the open agent turn's own flag stays false.
        listings = await world.threads.reads.list_threads(world.project_id, limit=100)
        listed = next(row for row in listings if row.thread_id == str(loaded.thread.thread_id))
        other = next(row for row in listings if row.thread_id == str(other_thread_id))
        call.cancel()

    assert overview.open_turn is not None
    assert overview.open_turn.turn_id == agent_turn, "the agent's turn is the open one"
    facts = thread_facts(overview)
    assert [(wait.turn_id, wait.approval) for wait in facts.projection.waits] == (
        [(str(waiting.turn_id), waiting.pending_approval)] if waits_for_approval else []
    )
    assert listed is not None
    # Spec: W-22 X02: the agent's tool run waiting is the Thread's and its step's wait, on
    # the list line and the overview alike.
    shown = ThreadDisplayStatus.APPROVAL if waits_for_approval else ThreadDisplayStatus.WORKING
    for projection in (facts.projection, listed.projection):
        assert projection.display_status is shown
        assert projection.current_step is not None
        assert (projection.current_step.display_state is StepDisplayState.APPROVAL) is (
            waits_for_approval
        )
    # Spec: WD-4 L-2a, D2-6 (Sol code review c1, C1-01): the open agent turn's own state, which
    # the composer reads, says the same; the run keeps its own.
    assert facts.detail.open_turn is not None
    assert facts.detail.open_turn.display_state is (
        StepDisplayState.APPROVAL if waits_for_approval else StepDisplayState.RUNNING
    )
    (run,) = facts.detail.open_runs
    assert run.display_state is (
        StepDisplayState.APPROVAL if waits_for_approval else StepDisplayState.RUNNING
    )
    assert [
        (wait.approval.tool.tool_name, wait.approval.request_id)
        for wait in listed.projection.waits
        if wait.approval is not None
    ] == ([(str(at(run_start, "tool", "tool", "name")), request_id)] if waits_for_approval else [])
    if waits_for_approval:
        (shown_wait,) = facts.projection.waits
        assert shown_wait.tool is not None, "the overview names the tool from its request"
    assert listed.attached_connector == str(world.connector_id)
    assert other.projection.waits == []
    assert other.attached_connector is None

    if waits_for_approval:
        # PK-11: historical final turns with stale approval flags leave the inbox.
        cancelled = await world.threads.conversation.cancel_turn(
            loaded.thread.thread_id, waiting.turn_id, world.host
        )
        assert cancelled.state is TurnState.CANCELLED
        refreshed = await world.threads.reads.listing(loaded.thread.thread_id)
        assert refreshed is not None
        assert refreshed.projection.waits == []
