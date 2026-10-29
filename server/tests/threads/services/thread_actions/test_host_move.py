"""The host moves a live Thread to another of their online PCs (Terra TR-B1b-02): one
`went_live` entry names the new PC, and the Thread stays live. A turn still open on the PC it
leaves holds the move. Fictional people and devices only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ConnectorId
from dmw.threads.domain.entries import HostingChange, HostingChangedPayload, HostingReason
from dmw.threads.domain.lifecycles import AgentSessionState, ThreadState
from dmw.threads.persistence.sessions_offers import StoredAgentSession
from dmw.threads.protocol.server_messages import AgentSessionCloseReason
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from dmw.kernel.ids import ThreadId
    from dmw.threads.connector_hub.hub import ConnectorHub
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def _start(world: World, *, with_workflow: bool) -> ThreadId:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional Thread that moves",
        workflow=world.workflow if with_workflow else None,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="move",
    )
    return loaded.thread.thread_id


def _second_pc(world: World) -> ConnectorId:
    laptop = ConnectorId.generate()
    world.identity.connectors[laptop] = world.host
    return laptop


async def test_the_host_moves_a_live_thread_to_another_of_their_pcs(world: World) -> None:
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)

    async with connected(world), connected(world, connector_id=laptop):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        moved = await world.threads.hosting.attach(thread_id, laptop, world.host)

    assert (moved.view.state, moved.view.attached_connector) == (ThreadState.LIVE, str(laptop))
    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    last = entries[-1].payload
    assert isinstance(last, HostingChangedPayload)
    assert (last.change, last.reason, last.connector_id) == (
        HostingChange.WENT_LIVE,
        HostingReason.ATTACHED,
        str(laptop),
    )


async def test_a_turn_open_on_the_pc_it_leaves_holds_the_move(world: World) -> None:
    thread_id = await _start(world, with_workflow=True)
    laptop = _second_pc(world)

    async with connected(world) as office, connected(world, connector_id=laptop):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await office.wait_for("turn.start")
        with pytest.raises(DmwError) as busy:
            await world.threads.hosting.attach(thread_id, laptop, world.host)

    assert busy.value.code is ErrorCode.THREAD_BUSY
    view = (await world.threads.runner.load(thread_id)).view
    assert view.attached_connector == str(world.connector_id)


async def test_a_move_closes_only_the_sessions_on_the_pc_it_leaves(world: World) -> None:
    """Sol S1: a session the Thread's new PC opened once it went live there stays open."""
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)

    def session(connector_id: ConnectorId) -> StoredAgentSession:
        now = world.clock.now()
        return StoredAgentSession(
            session_key=AgentSessionKey.generate().value,
            thread_id=thread_id.value,
            project_id=world.project_id.value,
            connector_id=connector_id.value,
            route={"kind": "agent", "agent_id": "fake", "model_id": None},
            permission_profile="dmw_tools_only",
            skill_servers=(),
            isolated=False,
            state=AgentSessionState.ACTIVE,
            opened_at=now,
            token_expires_at=now + timedelta(hours=1),
            closed_at=None,
            close_reason=None,
            close_delivered=False,
        )

    async with connected(world), connected(world, connector_id=laptop):
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        on_office, on_laptop = session(world.connector_id), session(laptop)
        for stored in (on_office, on_laptop):
            await world.threads.storage.sessions.insert(stored)
        await world.threads.hosting.attach(thread_id, laptop, world.host)

    still_active = await world.threads.storage.sessions.active_of_thread(thread_id)
    assert [stored.session_key for stored in still_active] == [on_laptop.session_key]


async def test_the_hosts_choice_and_the_move_are_one_step(world: World) -> None:
    """Sol S2: the settings the host chose are written, then it goes live on the new PC, with
    nothing run in between on the PC it leaves."""
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)
    chosen = world.settings().model_copy(update={"permission_profile": "chosen-profile"})

    async with connected(world), connected(world, connector_id=laptop):
        live = await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        moved = await world.threads.hosting.attach(
            thread_id,
            laptop,
            world.host,
            settings=chosen,
            expected_last_entry=live.view.last_number,
        )

    assert moved.view.settings.permission_profile == "chosen-profile"
    entries = await world.threads.reads.entries(thread_id, after=live.view.last_number, limit=10)
    assert [entry.kind.value for entry in entries] == ["settings_changed", "hosting_changed"]


async def test_a_close_between_the_choice_and_the_move_voids_the_move(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol S3: the settings and the go-live are one decision. A close another request appends
    in between makes the move refuse, and the log stays readable."""
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)
    hub_class = type(world.threads.connector_hub)
    close_sessions = hub_class.close_thread_sessions
    closed_in_between: list[bool] = []

    async def close_and_meanwhile_close_the_thread(
        hub: ConnectorHub,
        thread: ThreadId,
        reason: AgentSessionCloseReason,
        *,
        on: ConnectorId | None = None,
    ) -> None:
        await close_sessions(hub, thread, reason, on=on)
        if reason is AgentSessionCloseReason.SETTINGS_CHANGED and not closed_in_between:
            closed_in_between.append(True)
            await world.threads.hosting.close(thread, world.host, actor_administers_project=False)

    async with connected(world), connected(world, connector_id=laptop):
        live = await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        monkeypatch.setattr(
            hub_class, "close_thread_sessions", close_and_meanwhile_close_the_thread
        )
        with pytest.raises(DmwError) as moved:
            await world.threads.hosting.attach(
                thread_id,
                laptop,
                world.host,
                settings=world.settings().model_copy(update={"permission_profile": "chosen"}),
                expected_last_entry=live.view.last_number,
            )

    assert moved.value.code is ErrorCode.THREAD_LOG_CONFLICT
    assert (await world.threads.runner.load(thread_id)).view.state is ThreadState.CLOSED
