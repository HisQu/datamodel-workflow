"""What the live hub keeps and reads for the browsers following a Thread (threads.md T-15):
progress of a running turn is kept for late subscribers and dropped when the turn ends,
whether or not anyone followed it, and each Thread event is folded once for all followers."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, override

import pytest
from pydantic import TypeAdapter

from dmw.api.mcp.tools.item_tools import RunTool, RunToolInput
from dmw.kernel.action_decisions import AccessRemedy, PermissionRefusal, RemedyGroup
from dmw.kernel.events import EventBus
from dmw.kernel.ids import AgentSessionKey, UserId
from dmw.threads.domain.entries import user_author
from dmw.threads.domain.message_entries import MessagePayload
from dmw.threads.events import ThreadEntryAppended, ThreadStateChanged
from dmw.threads.live.hub import LiveHub, LivePolicy
from dmw.threads.live.messages import (
    ServerToBrowserMessage,
    ThreadStateMessage,
    TurnSnapshotMessage,
)
from dmw.threads.protocol.tool_turns import TOOL_RUNS_IN_TURN_FEATURE as TOOL_RUNS_IN_TURN
from dmw.threads.services.thread_log.log import EntryDraft, ThreadLog
from dmw.threads.services.thread_reads.reads import ThreadReads
from tests.support import at
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS
from tests.threads.services.mcp_calls.run_tool_support import (
    nth_turn_start,
    push_finished_run,
    reached,
    tool_context,
    tool_thread,
    units,
)
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.threads.domain.viewer_actions import ViewerAction
    from dmw.threads.services.thread_reads.reads import ThreadOverview
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


class Browser:
    def __init__(self) -> None:
        self.messages: list[ServerToBrowserMessage] = []

    async def send(self, text: str) -> None:
        self.messages.append(TypeAdapter(ServerToBrowserMessage).validate_json(text))

    async def close(self) -> None:
        """Only a browser that fell behind is closed; this one reads everything."""

    def of_type(self, message_type: str) -> list[ServerToBrowserMessage]:
        return [message for message in self.messages if message.type == message_type]

    def snapshot_turns(self) -> list[str]:
        return [
            message.turn_id for message in self.messages if isinstance(message, TurnSnapshotMessage)
        ]


async def _last_number(world: World, thread_id: ThreadId) -> int:
    return (await world.threads.reads.overview(thread_id)).loaded.view.last_number


async def test_a_finished_turns_progress_is_gone_for_a_browser_that_returns_later(
    world: World,
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate the fictional entry",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    hub = world.threads.live
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        turn_id = str(at(socket.of_type("turn.start")[0], "payload", "turn_id"))
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        socket.push(
            "turn.progress",
            {
                "turn_id": turn_id,
                "progress_sequence": 1,
                "events": [{"kind": "message_delta", "message_index": 0, "text": "Fictional"}],
            },
        )
        await socket.until_handled()

        during = Browser()
        connection = hub.open(during, world.host)
        await hub.subscribe(connection, thread_id, await _last_number(world, thread_id))
        hub.close(connection)
        assert during.snapshot_turns() == [turn_id]

        socket.push("turn.finished", finished_payload(turn_id))
        await socket.wait_for("turn.finished.ack")
        # Retired as the turn ends, though nobody follows the Thread (Sol round 3, S5).
        assert not hub._snapshots  # noqa: SLF001 - what the hub keeps is the point

    after = Browser()
    connection = hub.open(after, world.host)
    await hub.subscribe(connection, thread_id, await _last_number(world, thread_id))
    assert after.snapshot_turns() == []
    assert len(after.of_type("thread_state")) == 1


# Spec: WD-4 L-2a, R3-2 (a); Sol design review r0, F1: a tool run the agent asks for is its own
# turn, not the Run's open turn; a browser that follows while it runs still gets its progress.
async def test_a_late_follower_gets_the_progress_of_a_tool_run_the_agent_asked_for(
    processes_world: World,
) -> None:
    world = processes_world
    loaded, tool, _other = await tool_thread(world, start="automatic")
    thread_id = loaded.thread.thread_id
    hub = world.threads.live
    expanded = units(world, "Brother Ortwin")
    async with connected(world, features=[TOOL_RUNS, TOOL_RUNS_IN_TURN]) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        agent_start = await nth_turn_start(socket, 1)
        socket.push("turn.accepted", {"turn_id": at(agent_start, "turn_id"), "attempt": 1})
        await reached(world, agent_start)
        context = await tool_context(
            world, loaded, AgentSessionKey.parse(str(at(agent_start, "agent_session", "key")))
        )
        call = asyncio.create_task(
            RunTool().run(context, RunToolInput(tool=tool, inputs={"units": units(world, "Br.")}))
        )
        tool_start = await nth_turn_start(socket, 2)
        tool_turn = str(at(tool_start, "turn_id"))
        socket.push("turn.accepted", {"turn_id": tool_turn, "attempt": 1})
        socket.push(
            "turn.progress",
            {
                "turn_id": tool_turn,
                "progress_sequence": 1,
                "events": [{"kind": "work_progress", "done": 2, "total": 5}],
            },
        )
        await socket.until_handled()

        late = Browser()
        connection = hub.open(late, world.host)
        await hub.subscribe(connection, thread_id, await _last_number(world, thread_id))
        hub.close(connection)
        assert tool_turn in late.snapshot_turns()

        push_finished_run(socket, tool_start, {"expanded": expanded})
        await asyncio.wait_for(call, timeout=10)


async def test_one_thread_event_is_folded_once_for_all_its_followers(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional discussion",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    hub = LiveHub(
        world.threads.reads,
        LivePolicy(
            maximum_backfill_entries=1000,
            maximum_subscriptions_per_connection=5,
            maximum_queued_messages_per_connection=10,
        ),
    )
    browsers = [Browser() for _ in range(3)]
    for browser in browsers:
        await hub.subscribe(hub.open(browser, world.host), thread_id, 1)
        browser.messages.clear()

    overview = ThreadReads.overview
    folds: list[ThreadId] = []

    async def counted(reads: ThreadReads, counted_id: ThreadId) -> ThreadOverview:
        folds.append(counted_id)
        return await overview(reads, counted_id)

    monkeypatch.setattr(ThreadReads, "overview", counted)
    log = ThreadLog(world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=10)
    appended = await log.append(
        loaded.thread,
        EntryDraft(
            author=user_author(world.host),
            payload=MessagePayload(kind="message", text="Fictional note", mentions=()),
        ),
        expected_last=None,
    )
    await hub.on_entry_appended(
        ThreadEntryAppended(
            thread_id=thread_id, project_id=world.project_id, number=appended.entry.number
        )
    )

    assert folds == [thread_id]
    for browser in browsers:
        assert [message.type for message in browser.messages] == ["entries", "thread_state"]
        assert browser.messages[1] == browsers[0].messages[1]


class _HeldBrowser(Browser):
    """A browser whose first Thread state waits until released (BA10-01's paused send)."""

    def __init__(self, gate: asyncio.Event, entered: asyncio.Event) -> None:
        super().__init__()
        self._gate = gate
        self._entered = entered

    @override
    async def send(self, text: str) -> None:
        if '"type":"thread_state"' in text and not self._entered.is_set():
            self._entered.set()
            await self._gate.wait()
        await super().send(text)


async def test_every_follower_gets_a_threads_states_in_the_order_they_were_read(
    world: World,
) -> None:
    """BA10-01: one handler read a state, paused on its first follower's send; a later state
    reached the other follower first, which then got the older one: [2, 1]. Read and fan out
    in one order per Thread."""
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional discussion",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    hub = LiveHub(
        world.threads.reads,
        LivePolicy(
            maximum_backfill_entries=1000,
            maximum_subscriptions_per_connection=5,
            maximum_queued_messages_per_connection=10,
        ),
    )
    gate, entered = asyncio.Event(), asyncio.Event()
    entered.set()  # subscribing sends its state without waiting
    browsers = [_HeldBrowser(gate, entered) for _ in range(2)]
    for browser in browsers:
        await hub.subscribe(hub.open(browser, world.host), thread_id, 1)
        browser.messages.clear()
    entered.clear()

    older = asyncio.create_task(hub.on_state_changed(ThreadStateChanged(thread_id=thread_id)))
    await entered.wait()
    log = ThreadLog(world.threads.storage, events=EventBus(), now=world.clock.now, retry_limit=10)
    await log.append(
        loaded.thread,
        EntryDraft(
            author=user_author(world.host),
            payload=MessagePayload(kind="message", text="Fictional note", mentions=()),
        ),
        expected_last=None,
    )
    newer = asyncio.create_task(hub.on_state_changed(ThreadStateChanged(thread_id=thread_id)))
    await asyncio.sleep(0.2)
    gate.set()
    await asyncio.gather(older, newer)

    def states(browser: Browser) -> list[ThreadStateMessage]:
        return [message for message in browser.messages if isinstance(message, ThreadStateMessage)]

    async def both_delivered() -> bool | None:
        # The handlers only queue each state; the held browser's writer sends both once released.
        return True if all(len(states(browser)) == 2 for browser in browsers) else None

    await wait_until(both_delivered, "both states to reach every follower")
    for browser in browsers:
        projections = [message.facts.projection for message in states(browser)]
        numbers = [projection.through_entry for projection in projections]
        assert numbers == sorted(numbers)
        assert len(numbers) == 2
        revisions = [projection.revision for projection in projections]
        assert revisions == sorted(revisions)


class _OnlyHostComments:
    """Module A's COMMENT, as the hub asks it: here only the host may write in the project."""

    def __init__(self, host: UserId) -> None:
        self._host = host

    async def may_comment(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        del project_id
        return frozenset(person for person in people if person == self._host)

    async def see_others_runs(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        del project_id
        return frozenset(people)

    async def may_propose(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        del project_id
        return frozenset(people)

    async def may_remove(
        self, project_id: ProjectId, people: Collection[UserId]
    ) -> frozenset[UserId]:
        """Here the host alone may erase the project's Runs."""
        del project_id
        return frozenset(person for person in people if person == self._host)

    async def curating(
        self, project_id: ProjectId, people: Collection[UserId], items: object
    ) -> frozenset[UserId]:
        del project_id, people, items
        return frozenset()

    async def lacking_run(
        self, project_id: ProjectId, people: Collection[UserId], needs: object
    ) -> dict[UserId, AccessRemedy | None]:
        """Its Runs follow Workflows that need nothing beyond writing."""
        del project_id, people, needs
        return {}

    async def missing_remedies(
        self,
        project_id: ProjectId,
        *,
        lacking_comment: Collection[UserId],
        lacking_propose: Collection[UserId],
    ) -> tuple[dict[UserId, AccessRemedy], dict[UserId, AccessRemedy]]:
        del project_id, lacking_propose
        return dict.fromkeys(lacking_comment, _ASK_THE_HOST), {}


_ASK_THE_HOST = AccessRemedy(
    needs="view",
    holders=["Contributors"],
    holder_groups=[RemedyGroup(name="Contributors", system="contributors")],
    deciders=["Host Fictional"],
    can_request=True,
)


async def test_each_follower_gets_its_own_viewer_section(world: World) -> None:
    """Spec: W-22 landing 3 slice 2 (the map's option A): the viewer section is built for each
    caller and never broadcast; a reader who may not comment is offered no writing."""
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional discussion",
        workflow=None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    hub = LiveHub(
        world.threads.reads,
        LivePolicy(
            maximum_backfill_entries=1000,
            maximum_subscriptions_per_connection=5,
            maximum_queued_messages_per_connection=10,
        ),
        _OnlyHostComments(world.host),
    )
    host, reader = Browser(), Browser()
    await hub.subscribe(hub.open(host, world.host), thread_id, 1)
    await hub.subscribe(hub.open(reader, UserId.generate()), thread_id, 1)

    def offered(browser: Browser, name: str) -> ViewerAction:
        (state,) = browser.of_type("thread_state")
        assert isinstance(state, ThreadStateMessage)
        return next(action for action in state.viewer.actions if action.action == name)

    def posting(browser: Browser) -> ViewerAction:
        return offered(browser, "post_message")

    assert posting(host).refusal is None
    assert posting(reader).refusal is PermissionRefusal.MISSING_PERMISSION
    assert posting(reader).remedy == _ASK_THE_HOST, "module A's remedy reaches the follower (GS-8)"
    # F158 part 3's owner, 4 Nov 00:15 (R1): Remove is a viewer action the live state keeps too.
    assert offered(host, "remove").refusal is None
    assert offered(reader, "remove").refusal is PermissionRefusal.MISSING_PERMISSION
