"""The host moves a live Thread to another of their online PCs (Terra TR-B1b-02): one
`went_live` entry names the new PC, and the Thread stays live. A turn still open on the PC it
leaves holds the move. Fictional people and devices only."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import AgentSessionKey, ConnectorId
from dmw.threads import AgentRoute
from dmw.threads.domain.entries import HostingChange, HostingChangedPayload, HostingReason
from dmw.threads.domain.lifecycles import AgentSessionState, ThreadState
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind
from dmw.threads.persistence.sessions_offers import StoredAgentSession
from dmw.threads.services.thread_actions.thread_control import Hosting
from dmw.threads.services.turns.runner import Runner
from tests.threads.fictional_threads import AGENT_ID
from tests.threads.hub_support import connected
from tests.threads.services.turns.test_run_to_runs import _started
from tests.threads.waiting import wait_until

ADVANCE_SECONDS: Final = 3.0
"""How long the move waits for an advance that may land in it; it can't, once it holds the
Thread, and the move goes on."""
OTHER_REQUEST_SECONDS: Final = 10.0
"""How long a move waits for another request's entry to land in it."""

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.kernel.ids import ThreadId, UserId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView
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


async def _until_written_after(world: World, thread_id: ThreadId, number: int) -> None:
    """Until another request's entry follows entry `number`."""

    async def written() -> bool | None:
        return bool(await world.threads.reads.entries(thread_id, after=number, limit=1)) or None

    await wait_until(written, "the other request's entry", within=OTHER_REQUEST_SECONDS)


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


async def test_an_attach_without_settings_holds_only_on_the_entry_the_host_saw(
    world: World,
) -> None:
    """Sol r1 on e4e54e4ba, R6: the host's choice of PC, with no settings change, is made on
    the log they saw; another tab's attach meanwhile refuses it instead of moving the Run."""
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)
    seen = (await world.threads.runner.load(thread_id)).view.last_number

    async with connected(world), connected(world, connector_id=laptop):
        await world.threads.hosting.attach(thread_id, laptop, world.host)
        with pytest.raises(DmwError) as refused:
            await world.threads.hosting.attach(
                thread_id, world.connector_id, world.host, expected_last_entry=seen
            )
    assert refused.value.code is ErrorCode.THREAD_LOG_CONFLICT
    after = await world.threads.runner.load(thread_id)
    assert after.view.attached_connector == str(laptop)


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
    """Sol S2 and "One stored event" (Johannes, 26 Nov): the settings the host chose and the
    go-live on the new PC are one stored entry, so no crash or turn can come between them."""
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
    (moved_entry,) = entries
    payload = moved_entry.payload
    assert isinstance(payload, HostingChangedPayload)
    assert payload.format == 2
    assert payload.settings is not None
    assert payload.settings.settings.permission_profile == "chosen-profile"


async def test_an_entry_before_the_move_with_a_choice_voids_it_and_stores_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol S3 and "One stored event": the choice holds only on the log it was made on. A
    rename that lands before the go-live refuses the move; neither the settings nor the move
    are stored, and the sessions under the settings that stay are kept."""
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)
    hosting_entry = Hosting._hosting_entry  # noqa: SLF001 - the step the race precedes
    other_requests: list[asyncio.Task[ThreadEntry]] = []

    async def rename_first(
        hosting: Hosting,
        moving: ThreadId,
        actor: UserId,
        decide: Callable[[PathView], HostingChangedPayload | None],
    ) -> PathView | None:
        last = (await world.threads.runner.load(moving)).view.last_number
        # Its own request, as it would be: its entry lands unlocked, and its advance after it
        # waits for the move, which holds the Thread.
        renaming = hosting.rename(
            moving, title="Renamed meanwhile", expected_last_entry=last, actor=actor
        )
        other_requests.append(asyncio.create_task(renaming))
        await _until_written_after(world, moving, last)
        return await hosting_entry(hosting, moving, actor, decide)

    async with connected(world), connected(world, connector_id=laptop):
        live = await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        on_office = _session(world, thread_id, world.connector_id)
        await world.threads.storage.sessions.insert(on_office)
        monkeypatch.setattr(Hosting, "_hosting_entry", rename_first)
        with pytest.raises(DmwError) as moved:
            await world.threads.hosting.attach(
                thread_id,
                laptop,
                world.host,
                settings=world.settings().model_copy(update={"permission_profile": "chosen"}),
                expected_last_entry=live.view.last_number,
            )
        monkeypatch.undo()
        await asyncio.gather(*other_requests)
        after = (await world.threads.runner.load(thread_id)).view

    assert moved.value.code is ErrorCode.THREAD_LOG_CONFLICT
    assert after.last_number == live.view.last_number + 1, "the rename alone"
    assert (after.attached_connector, after.settings) == (
        str(world.connector_id),
        live.view.settings,
    )
    still_active = await world.threads.storage.sessions.active_of_thread(thread_id)
    assert [stored.session_key for stored in still_active] == [on_office.session_key]


async def test_a_move_with_a_choice_during_an_open_turn_writes_and_closes_nothing(
    world: World,
) -> None:
    """W's finding on 6b1e86b78: the open turn on the PC it leaves is checked before anything is
    written; the host's choice isn't written and the turn's session stays open."""
    thread_id = await _start(world, with_workflow=True)
    laptop = _second_pc(world)

    async with connected(world) as office, connected(world, connector_id=laptop):
        live = await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await office.wait_for("turn.start")
        before = await world.threads.runner.load(thread_id)
        sessions = await world.threads.storage.sessions.active_of_thread(thread_id)
        with pytest.raises(DmwError) as busy:
            await world.threads.hosting.attach(
                thread_id,
                laptop,
                world.host,
                settings=world.settings().model_copy(update={"permission_profile": "chosen"}),
                expected_last_entry=before.view.last_number,
            )
        after = await world.threads.runner.load(thread_id)
        still_open = await world.threads.storage.sessions.active_of_thread(thread_id)

    assert busy.value.code is ErrorCode.THREAD_BUSY
    assert after.view.last_number == before.view.last_number, "nothing is written"
    assert after.view.settings == live.view.settings
    assert [stored.session_key for stored in still_open] == [
        stored.session_key for stored in sessions
    ]


def _session(world: World, thread_id: ThreadId, connector_id: ConnectorId) -> StoredAgentSession:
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


async def test_the_offline_sweep_leaves_the_sessions_of_the_pc_the_thread_moved_to(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol R3 S5: the sweep picks a Thread live on an offline PC; the host moves it before the
    sweep saves it. The sweep saves nothing and closes only the offline PC's sessions."""
    thread_id = await _start(world, with_workflow=False)
    laptop = _second_pc(world)
    hosting_class = type(world.threads.hosting)
    save_after_offline = hosting_class.save_after_offline

    async with connected(world, connector_id=laptop):
        async with connected(world):
            await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        on_laptop = _session(world, thread_id, laptop)

        async def move_meanwhile_then_save(
            hosting: Hosting,
            thread: ThreadId,
            reason: HostingReason,
            *,
            connector_id: ConnectorId,
        ) -> None:
            await hosting.attach(thread, laptop, world.host)
            await world.threads.storage.sessions.insert(on_laptop)
            await save_after_offline(hosting, thread, reason, connector_id=connector_id)

        monkeypatch.setattr(hosting_class, "save_after_offline", move_meanwhile_then_save)
        world.clock.advance(timedelta(seconds=61))
        await world.threads.maintenance.sweep()
        view = (await world.threads.runner.load(thread_id)).view

    assert (view.state, view.attached_connector) == (ThreadState.LIVE, str(laptop))
    still_active = await world.threads.storage.sessions.active_of_thread(thread_id)
    assert [stored.session_key for stored in still_active] == [on_laptop.session_key]


async def test_a_wake_pending_from_a_run_to_runs_after_the_move_with_its_choice(
    processes_world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sol r2 R2-1 (F162): a run to a step is answered before the runner advances. If that
    advance lands before the go-live with its settings, it would request the step on the PC the
    Thread leaves and void the move. It waits for the move."""
    world = processes_world
    thread_id = await _started(world)
    laptop = _second_pc(world)
    # A choice its new PC can run: the LLM it reports (a profile it lacks would start no turn).
    route = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id="fake-model-a")
    chosen = world.settings().model_copy(update={"route": route})
    advance, hosting_entry = Runner.advance, Hosting._hosting_entry  # noqa: SLF001
    go, advanced = asyncio.Event(), asyncio.Event()

    async def held(runner: Runner, held_thread: ThreadId) -> None:
        await go.wait()
        await advance(runner, held_thread)
        advanced.set()

    async def lets_the_advance_in(
        hosting: Hosting,
        moving: ThreadId,
        actor: UserId,
        decide: Callable[[PathView], HostingChangedPayload | None],
    ) -> PathView | None:
        go.set()  # the moment before the go-live with its settings
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(advanced.wait(), ADVANCE_SECONDS)
        return await hosting_entry(hosting, moving, actor, decide)

    async with connected(world) as desk, connected(world, connector_id=laptop) as moved_to:
        live = await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        monkeypatch.setattr(Runner, "advance", held)
        await world.threads.hosting.workflow_action(
            thread_id,
            event=WorkflowEventKind.RUN_TO,
            step_key="comment",
            expected_last_entry=live.view.last_number,
            actor=world.host,
        )
        monkeypatch.setattr(Hosting, "_hosting_entry", lets_the_advance_in)
        moved = await world.threads.hosting.attach(
            thread_id,
            laptop,
            world.host,
            settings=chosen,
            expected_last_entry=live.view.last_number + 1,
        )
        monkeypatch.undo()
        await world.threads.wakes.settled()
        await moved_to.wait_for("turn.start")
        assert not desk.of_type("turn.start"), "no turn on the PC the Thread left"

    assert (moved.view.attached_connector, moved.view.settings.route) == (str(laptop), route)
