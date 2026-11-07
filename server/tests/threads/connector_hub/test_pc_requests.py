"""What a person asks of their own PC through the server (F85, F122, F159, C1-I1): the hub
sends the request to the named connector only if it speaks the request's feature, and returns
that connector's one answer, or why none came. An agent account operation is then followed
until it ends, on the connection it was sent on only, and never sent again."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ConnectorId, UserId, generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import (
    AgentSignInStart,
    PageOpening,
    PageSection,
    PcRequestUnanswered,
    UpdateRequested,
)
from dmw.threads.connector_hub import pc_requests
from dmw.threads.connector_hub.account_operations import AccountRequest
from dmw.threads.protocol.agent_account_messages import (
    AGENT_ACCOUNT_FEATURE,
    AgentAccountAction,
    AgentAccountRefusal,
    AgentAccountState,
)
from dmw.threads.protocol.agent_sign_in_messages import AGENT_SIGN_IN_FEATURE
from dmw.threads.protocol.page_messages import PAGES_FEATURE
from dmw.threads.protocol.turns import AgentSetupKind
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


def _sign_out(key: str = "click-1") -> AccountRequest:
    return AccountRequest(
        client_request_id=key,
        agent_id="fake-agent",
        setup=AgentSetupKind.DMW_ONLY,
        action=AgentAccountAction.SIGN_OUT,
    )


async def test_a_sign_out_reaches_exactly_its_target_and_is_followed_to_its_end(
    world: World,
) -> None:
    """C1-I1, C1-F2: the person's sign-out of one agent's DMW-only sign-in reaches that PC's
    connector once, naming exactly that agent, setup and action. Its answer and reports are
    applied in the order the connector sent them, and an end stays."""
    operations = world.threads.connector_hub.account_operations
    with pytest.raises(DmwError) as offline:
        await operations.request(world.connector_id, world.host, _sign_out())
    assert offline.value.code is ErrorCode.CONNECTOR_OFFLINE
    async with connected(world, features=[AGENT_ACCOUNT_FEATURE]) as socket:
        asking = asyncio.create_task(
            operations.request(world.connector_id, world.host, _sign_out())
        )
        await socket.wait_for("agent_account.start")
        (start,) = socket.of_type("agent_account.start")
        operation_id = str(at(start, "payload", "operation_id"))
        assert at(start, "payload") == {
            "operation_id": operation_id,
            "agent_id": "fake-agent",
            "setup": "dmw_only",
            "action": "sign_out",
        }
        # Back to back: applied in this order, so the change comes after the answer.
        socket.push(
            "agent_account.started",
            {"operation_id": operation_id, "outcome": "starting"},
            in_reply_to=str(start["message_id"]),
        )
        socket.push("agent_account.changed", {"operation_id": operation_id, "state": "checking"})
        answered = await asking
        await socket.until_handled()
        assert answered.operation_id == operation_id
        (followed,) = operations.of_connector(world.connector_id, world.host)
        assert followed.state is AgentAccountState.CHECKING

        socket.push("agent_account.changed", {"operation_id": operation_id, "state": "succeeded"})
        socket.push("agent_account.changed", {"operation_id": operation_id, "state": "starting"})
        await socket.until_handled()
        (ended,) = operations.of_connector(world.connector_id, world.host)
        assert ended.state is AgentAccountState.SUCCEEDED
        assert len(socket.of_type("agent_account.start")) == 1


async def test_a_sign_out_is_never_sent_again_after_its_connection_ended(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A4: the destructive request goes out once, on the connection of the moment. When that
    connection ends unanswered, it ends `no_answer`, and the next connection is never sent it,
    not even when the same request is repeated."""
    operations = world.threads.connector_hub.account_operations
    monkeypatch.setattr(pc_requests, "PC_REQUEST_ANSWER_SECONDS", 0.05)
    async with connected(world, features=[AGENT_ACCOUNT_FEATURE]) as first:
        asking = asyncio.create_task(
            operations.request(world.connector_id, world.host, _sign_out())
        )
        await first.wait_for("agent_account.start")
    unanswered = await asking
    assert unanswered.state is PcRequestUnanswered.NO_ANSWER
    async with connected(world, features=[AGENT_ACCOUNT_FEATURE]) as second:
        repeated = await operations.request(world.connector_id, world.host, _sign_out())
        await second.until_handled()
        assert repeated.operation_id == unanswered.operation_id
        assert repeated.state is PcRequestUnanswered.NO_ANSWER
        assert second.of_type("agent_account.start") == []


async def test_a_repeated_request_sends_nothing_and_its_key_for_another_request_conflicts(
    world: World,
) -> None:
    """A5: a retry while the first waits returns that operation as it is; the same key for a
    sign-in instead is refused; one frame went out."""
    operations = world.threads.connector_hub.account_operations
    async with connected(world, features=[AGENT_ACCOUNT_FEATURE]) as socket:
        asking = asyncio.create_task(
            operations.request(world.connector_id, world.host, _sign_out())
        )
        await socket.wait_for("agent_account.start")
        retried = await operations.request(world.connector_id, world.host, _sign_out())
        assert retried.state == "requested"
        signing_in = AccountRequest(
            client_request_id="click-1",
            agent_id="fake-agent",
            setup=AgentSetupKind.DMW_ONLY,
            action=AgentAccountAction.SIGN_IN,
        )
        with pytest.raises(DmwError) as conflict:
            await operations.request(world.connector_id, world.host, signing_in)
        assert conflict.value.code is ErrorCode.IDEMPOTENCY_KEY_CONFLICT
        (start,) = socket.of_type("agent_account.start")
        socket.push(
            "agent_account.started",
            {"operation_id": retried.operation_id, "outcome": "busy"},
            in_reply_to=str(start["message_id"]),
        )
        assert (await asking).state is AgentAccountRefusal.BUSY


async def test_an_answer_naming_another_operation_neither_counts_nor_wakes_the_request(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """I2, sol-loop S2: an answer to the start that names another operation is not its answer.
    The request keeps waiting, so it ends `no_answer` when its time is up, and a later answer
    changes nothing."""
    operations = world.threads.connector_hub.account_operations
    monkeypatch.setattr(pc_requests, "PC_REQUEST_ANSWER_SECONDS", 0.2)
    async with connected(world, features=[AGENT_ACCOUNT_FEATURE]) as socket:
        asking = asyncio.create_task(
            operations.request(world.connector_id, world.host, _sign_out())
        )
        await socket.wait_for("agent_account.start")
        (start,) = socket.of_type("agent_account.start")
        socket.push(
            "agent_account.started",
            {"operation_id": str(generate_uuid7()), "outcome": "succeeded"},
            in_reply_to=str(start["message_id"]),
        )
        answered = await asking
        socket.push(
            "agent_account.started",
            {"operation_id": answered.operation_id, "outcome": "starting"},
            in_reply_to=str(start["message_id"]),
        )
        await socket.until_handled()
        assert answered.state is PcRequestUnanswered.NO_ANSWER
        (followed,) = operations.of_connector(world.connector_id, world.host)
        assert followed.state is PcRequestUnanswered.NO_ANSWER


async def test_another_pcs_connector_cannot_report_on_an_operation(world: World) -> None:
    """A2: a second authenticated connector, another person's, naming the operation's ID
    changes nothing."""
    operations = world.threads.connector_hub.account_operations
    stranger = ConnectorId.generate()
    world.identity.connectors[stranger] = UserId.generate()
    async with (
        connected(world, features=[AGENT_ACCOUNT_FEATURE]) as owner,
        connected(world, connector_id=stranger, features=[AGENT_ACCOUNT_FEATURE]) as other,
    ):
        asking = asyncio.create_task(
            operations.request(world.connector_id, world.host, _sign_out())
        )
        await owner.wait_for("agent_account.start")
        (start,) = owner.of_type("agent_account.start")
        operation_id = str(at(start, "payload", "operation_id"))
        other.push(
            "agent_account.started",
            {"operation_id": operation_id, "outcome": "succeeded"},
            in_reply_to=str(start["message_id"]),
        )
        other.push("agent_account.changed", {"operation_id": operation_id, "state": "succeeded"})
        await other.until_handled()
        (followed,) = operations.of_connector(world.connector_id, world.host)
        assert followed.state == "requested"
        owner.push(
            "agent_account.started",
            {"operation_id": operation_id, "outcome": "starting"},
            in_reply_to=str(start["message_id"]),
        )
        assert (await asking).state is AgentAccountState.STARTING


async def test_a_report_with_a_field_it_does_not_carry_is_refused_without_its_value(
    world: World,
) -> None:
    """A8 and the strict-payload exception (7 Nov 2026), server end: a report that tries to
    carry a sign-in address is answered `protocol_message_invalid`, naming the field and never
    its value, and changes nothing."""
    operations = world.threads.connector_hub.account_operations
    address = "https://provider.example.invalid/device?user_code=FICT-IONAL"
    async with connected(world, features=[AGENT_ACCOUNT_FEATURE]) as socket:
        asking = asyncio.create_task(
            operations.request(world.connector_id, world.host, _sign_out())
        )
        await socket.wait_for("agent_account.start")
        (start,) = socket.of_type("agent_account.start")
        operation_id = str(at(start, "payload", "operation_id"))
        socket.push(
            "agent_account.started",
            {"operation_id": operation_id, "outcome": "starting"},
            in_reply_to=str(start["message_id"]),
        )
        await asking
        smuggled = socket.push(
            "agent_account.changed",
            {"operation_id": operation_id, "state": "awaiting_person", "sign_in_address": address},
        )
        await socket.wait_for("error", in_reply_to=smuggled)
        (error,) = [sent for sent in socket.of_type("error") if sent["in_reply_to"] == smuggled]
        assert at(error, "payload", "problem", "code") == "protocol_message_invalid"
        assert "sign_in_address" in compact_json_text(at(error, "payload", "problem", "details"))
        assert address not in compact_json_text(error)
        (followed,) = operations.of_connector(world.connector_id, world.host)
        assert followed.state is AgentAccountState.STARTING


async def test_an_older_connector_is_never_sent_an_account_request(world: World) -> None:
    """A11, I7: without `agent_account/1` the answer is `update_needed`, nothing is sent and
    nothing is followed; its older sign-in feature still works (the F122 test above)."""
    operations = world.threads.connector_hub.account_operations
    async with connected(world, features=[AGENT_SIGN_IN_FEATURE]) as older:
        answered = await operations.request(world.connector_id, world.host, _sign_out())
        assert answered.state is PcRequestUnanswered.UPDATE_NEEDED
        assert older.of_type("agent_account.start") == []
        assert operations.of_connector(world.connector_id, world.host) == ()
