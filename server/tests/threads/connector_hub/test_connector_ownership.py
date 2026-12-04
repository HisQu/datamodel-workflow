"""A second authenticated connector cannot report another connector's work."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, TurnId, generate_uuid7
from dmw.threads.protocol.turns import TurnFinished
from tests.support import at
from tests.threads.fictional_threads import finished_payload
from tests.threads.hub_support import connected

if TYPE_CHECKING:
    from collections.abc import Mapping

    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


@pytest.mark.parametrize(
    "message_type",
    [
        "turn.accepted",
        "turn.rejected",
        "turn.status",
        "turn.progress",
        "turn.finished",
        "turn.cancel.ack",
        "agent_session.closed",
    ],
)
async def test_foreign_connector_messages_are_refused(world: World, message_type: str) -> None:
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Fictional ownership check",
        workflow=world.workflow,
        bindings=world.bindings,
        settings=world.settings(),
        actor=world.host,
        client_key="start",
    )
    foreign = ConnectorId(generate_uuid7())
    world.identity.connectors[foreign] = world.host
    async with connected(world) as owner:
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        await owner.wait_for("turn.start")
        turn_id = str(at(owner.of_type("turn.start")[0], "payload", "turn_id"))
        turn = await world.threads.storage.turns.find(TurnId.parse(turn_id))
        assert turn is not None
        assert turn.session_key is not None
        before = await world.threads.runner.load(loaded.thread.thread_id)
        payloads: dict[str, Mapping[str, object]] = {
            "turn.accepted": {"turn_id": turn_id, "attempt": 1},
            "turn.rejected": {
                "turn_id": turn_id,
                "attempt": 1,
                "retriable": True,
                "problem": finished_payload(turn_id, outcome="failed")["problem"],
            },
            "turn.status": {"turn_id": turn_id, "state": "running"},
            "turn.progress": {"turn_id": turn_id, "progress_sequence": 1, "events": []},
            "turn.finished": finished_payload(turn_id),
            "turn.cancel.ack": {"turn_id": turn_id, "state": "unknown"},
            "agent_session.closed": {
                "session_key": str(turn.session_key),
                "reason": "agent_exited",
            },
        }
        async with connected(world, connector_id=foreign) as attacker:
            attacker.push(message_type, payloads[message_type])
            await attacker.wait_for("error")
            assert (
                at(attacker.of_type("error")[0], "payload", "problem", "code")
                == "permission_denied"
            )
            assert not attacker.of_type("turn.finished.ack")
        assert await world.threads.storage.turns.find(turn.turn_id) == turn
        after = await world.threads.runner.load(loaded.thread.thread_id)
        assert after.view.last_number == before.view.last_number
        session = await world.threads.storage.sessions.find(turn.session_key)
        assert session is not None
        assert session.state.value == "active"
        with pytest.raises(DmwError) as error:
            await world.threads.results.accept(
                TurnFinished.model_validate(finished_payload(turn_id)), foreign
            )
        assert error.value.code is ErrorCode.PERMISSION_DENIED
