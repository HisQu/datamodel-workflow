"""What a person asks of their own PC through the server (F85, F122, F159): the hub sends the
request to the named connector only if it speaks the request's feature, and returns that
connector's one answer, or why none came."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads import (
    AgentProgramChoice,
    AgentSignInStart,
    AgentSignOutAction,
    AgentSignOutRequest,
    AgentSignOutStart,
    PageOpening,
    PageSection,
    PcRequestUnanswered,
    UpdateRequested,
)
from dmw.threads.connector_hub import pc_requests
from dmw.threads.protocol.agent_program_messages import AGENT_PROGRAMS_FEATURE
from dmw.threads.protocol.agent_sign_in_messages import AGENT_SIGN_IN_FEATURE
from dmw.threads.protocol.agent_sign_out_messages import AGENT_SIGN_OUT_FEATURE
from dmw.threads.protocol.page_messages import PAGES_FEATURE
from dmw.threads.protocol.update_messages import UPDATES_FEATURE
from tests.support import at
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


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


async def test_an_agent_sign_out_reaches_only_a_connector_that_can_and_its_answer_comes_back(
    world: World,
) -> None:
    """IM-CONNECTORS (30 Nov): the web app asks one connected PC to sign an agent out, or to
    change its account; the request names the agent, the action and whether the person
    accepted signing out their own login, and the connector's answer comes back. A connector
    too old to sign agents out is never sent it, so the app tells the person to update it."""
    hub = world.threads.connector_hub
    change = AgentSignOutRequest(
        agent_id="fake-agent", action=AgentSignOutAction.CHANGE_ACCOUNT, own_login=False
    )
    with pytest.raises(DmwError) as offline:
        await hub.start_agent_sign_out(world.connector_id, change)
    assert offline.value.code is ErrorCode.CONNECTOR_OFFLINE
    async with connected(world, features=[PAGES_FEATURE, AGENT_SIGN_IN_FEATURE]) as older:
        assert await hub.start_agent_sign_out(world.connector_id, change) is (
            PcRequestUnanswered.UPDATE_NEEDED
        )
    assert older.of_type("agent_sign_out.start") == []
    async with connected(world, features=[AGENT_SIGN_OUT_FEATURE]) as socket:
        asking = asyncio.create_task(hub.start_agent_sign_out(world.connector_id, change))
        await socket.wait_for("agent_sign_out.start")
        request = socket.of_type("agent_sign_out.start")[0]
        assert at(request, "payload") == {
            "agent_id": "fake-agent",
            "action": "change_account",
            "own_login": False,
        }
        socket.push(
            "agent_sign_out.started",
            {"outcome": "own_login"},
            in_reply_to=str(request["message_id"]),
        )
        assert await asking is AgentSignOutStart.OWN_LOGIN


async def test_the_tested_program_is_chosen_on_the_named_connector_and_its_answer_comes_back(
    world: World,
) -> None:
    """ADR-0046 D-5 (#203): the PC's owner asks in the app that one agent run the program the
    connector's release pins; the request names only the agent, never a program, version or
    place, and the connector's answer comes back. An older connector is never sent it, so the
    app offers its update instead."""
    hub = world.threads.connector_hub
    with pytest.raises(DmwError) as offline:
        await hub.use_tested_program(world.connector_id, "fake-agent")
    assert offline.value.code is ErrorCode.CONNECTOR_OFFLINE
    async with connected(world, features=[AGENT_SIGN_IN_FEATURE]) as older:
        assert await hub.use_tested_program(world.connector_id, "fake-agent") is (
            PcRequestUnanswered.UPDATE_NEEDED
        )
    assert older.of_type("agent_program.use_tested") == []
    async with connected(world, features=[AGENT_PROGRAMS_FEATURE]) as socket:
        asking = asyncio.create_task(hub.use_tested_program(world.connector_id, "fake-agent"))
        await socket.wait_for("agent_program.use_tested")
        request = socket.of_type("agent_program.use_tested")[0]
        assert at(request, "payload") == {"agent_id": "fake-agent"}
        socket.push(
            "agent_program.chosen",
            {"outcome": "downloading"},
            in_reply_to=str(request["message_id"]),
        )
        assert await asking is AgentProgramChoice.DOWNLOADING


async def test_update_reaches_only_a_connector_with_a_tray_and_the_server_chooses_nothing(
    world: World,
) -> None:
    """F159: the owner's Update reaches one connected PC's connector, which passes it to its
    tray; the request names no release and no moment, so the tray decides what installs. A
    connector without a tray, or an older one, is never sent it and the page offers its
    installer instead."""
    hub = world.threads.connector_hub
    with pytest.raises(DmwError) as offline:
        await hub.ask_to_install_update(world.connector_id)
    assert offline.value.code is ErrorCode.CONNECTOR_OFFLINE
    async with connected(world, features=[PAGES_FEATURE]) as without_tray:
        assert await hub.ask_to_install_update(world.connector_id) is (
            PcRequestUnanswered.UPDATE_NEEDED
        )
    assert without_tray.of_type("update.install") == []
    async with connected(world, features=[UPDATES_FEATURE]) as socket:
        assert await hub.ask_to_install_update(world.connector_id) is UpdateRequested.SENT
        await socket.wait_for("update.install")
        assert at(socket.of_type("update.install")[0], "payload") == {}
