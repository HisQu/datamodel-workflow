"""Agent setups (agent-profiles.md AP-1, AP-3, AP-6): "DMW only" reaches the connector,
wins over the user's setup, and the setup the agent ran with is kept on the result by
names and digests."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.threads import AgentSetupKind
from dmw.threads.domain.turn_entries import TurnFinishedPayload, TurnRequestedPayload
from dmw.threads.preparation.turn_policy import turn_agent_setup
from tests.support import at
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from pydantic import JsonValue

    from tests.threads.support import World

EXTEND = AgentSetupKind.EXTEND
DMW_ONLY = AgentSetupKind.DMW_ONLY

_DIGEST = "sha256:" + "a" * 64

_RAN_WITH: dict[str, JsonValue] = {
    "setup": "dmw_only",
    "personal_layer": None,
    "dmw_layer": {"instructions_sha256": _DIGEST, "skills": [], "skills_offered_by": "mcp"},
    "setup_digest": "sha256-jcs:" + "b" * 64,
}


@pytest.mark.parametrize(
    ("thread", "requested", "expected"),
    [
        (EXTEND, EXTEND, EXTEND),
        (DMW_ONLY, EXTEND, DMW_ONLY),
        (EXTEND, DMW_ONLY, DMW_ONLY),
    ],
)
def test_dmw_only_wins_from_the_thread_setting_or_the_request(
    thread: AgentSetupKind, requested: AgentSetupKind, expected: AgentSetupKind
) -> None:
    assert turn_agent_setup(thread, requested) is expected


@pytest.mark.mongo_integration
@pytest.mark.asyncio
async def test_a_dmw_only_thread_sends_dmw_only_and_keeps_what_the_agent_ran_with(
    world: World,
) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Annotate the fictional entry with DMW only",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings().model_copy(update={"agent_setup": DMW_ONLY}),
        actor=world.host,
        client_key="start-dmw-only",
    )
    async with connected(world) as socket:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await socket.wait_for("turn.start")
        start = at(socket.of_type("turn.start")[0], "payload")
        assert at(start, "agent_setup") == "dmw_only"
        turn_id = str(at(start, "turn_id"))
        socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
        socket.push("turn.finished", {**finished_payload(turn_id), "agent_setup": _RAN_WITH})
        await socket.wait_for("turn.finished.ack")

    entries = await world.threads.reads.entries(loaded.thread.thread_id, after=0, limit=200)
    requested = next(e.payload for e in entries if isinstance(e.payload, TurnRequestedPayload))
    finished = next(e.payload for e in entries if isinstance(e.payload, TurnFinishedPayload))
    assert requested.agent_setup is DMW_ONLY
    assert finished.agent_setup is not None
    assert finished.agent_setup.setup is DMW_ONLY
    assert finished.agent_setup.dmw_layer.instructions_sha256 == _DIGEST
