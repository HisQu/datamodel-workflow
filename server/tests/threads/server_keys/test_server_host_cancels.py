"""A server host's cancelled turns: a cancelled turn ends in `turn.finished` (connector.md
CN-11), since the turn's record finishes only on a result (threads.md, As built: the turn
record); a cancel never cuts the release or the charge of its reservation short (Q-50). The
test speaks as the hub through the host's in-process socket; the gateway is a fake and every
key and value is fictional."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.json_forms import compact_json_text
from dmw.threads.protocol.turns import ProviderContact, TurnFinished, TurnOutcome
from tests.support import at
from tests.threads.hub_support import next_from_host, server_host
from tests.threads.server_keys.test_server_host_turns import MEMBER, Admission, _bench, _turn
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    import uuid

    from pydantic import JsonValue

    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.server_keys.budgets import Reservation, Settlement
    from dmw.threads.server_keys.model import ServerKey
    from dmw.threads.server_keys.ports import ServerKeyRecords

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

_LATER_SECONDS = 0.1
"""Long enough for a turn to take in a cancel before the next thing happens to it."""


class _HeldOnceReserved:
    """Key records whose reservation is written, then held before the runner hears of it."""

    def __init__(self, records: ServerKeyRecords, admission: Admission) -> None:
        self._records = records
        self._admission = admission

    def __getattr__(self, name: str) -> object:
        return getattr(self._records, name)

    async def reserve(self, key: ServerKey, period: str, calls: int) -> Reservation:
        reservation = await self._records.reserve(key, period, calls)
        await self._admission.hold()
        return reservation


class _HeldWhileSettling:
    """Key records whose settlement waits before it is written."""

    def __init__(self, records: ServerKeyRecords, settling: Admission) -> None:
        self._records = records
        self._settling = settling

    def __getattr__(self, name: str) -> object:
        return getattr(self._records, name)

    async def settle(
        self, key_id: uuid.UUID, *, reserved_calls: int, settlement: Settlement
    ) -> None:
        await self._settling.hold()
        await self._records.settle(key_id, reserved_calls=reserved_calls, settlement=settlement)


def _to_host(message_type: str, payload: dict[str, JsonValue]) -> str:
    return compact_json_text(
        {"type": message_type, "message_id": str(generate_uuid7()), "payload": payload}
    )


@pytest.mark.parametrize(
    "held",
    [
        pytest.param(None, id="before its admission started"),
        pytest.param("asking_module_a", id="while module A is asked"),
        pytest.param("reserved", id="once its calls are reserved"),
    ],
)
async def test_a_turn_cancelled_while_it_is_admitted_ends_cancelled_and_keeps_no_reservation(
    connection: DatabaseConnection, held: str | None
) -> None:
    """A cancel that ends nothing leaves the turn's record `cancelling` while the host is
    online. The turn reached no provider, so nothing is charged."""
    bench = await _bench(connection, MEMBER)
    admission = Admission()
    if held == "asking_module_a":
        bench.asking_module_a = admission
    elif held == "reserved":
        bench.keys = cast("ServerKeyRecords", _HeldOnceReserved(bench.keys, admission))
    turn = _turn()
    start = _to_host("turn.start", turn.model_dump(mode="json", by_alias=True))
    cancel = _to_host("turn.cancel", {"turn_id": turn.turn_id, "reason": "participant"})

    async with server_host(bench.runner()) as (_, socket):
        await socket.send(start)
        if held is not None:
            await asyncio.wait_for(admission.reached.wait(), 5)
        await socket.send(cancel)
        acknowledged = await next_from_host(socket)
        admission.go_on.set()
        finished = await next_from_host(socket)

    assert (acknowledged["type"], at(acknowledged, "payload", "state")) == (
        "turn.cancel.ack",
        "cancelling",
    )
    assert finished["type"] == "turn.finished"
    result = TurnFinished.model_validate(finished["payload"])
    assert (result.turn_id, result.outcome, result.problem) == (
        turn.turn_id,
        TurnOutcome.CANCELLED,
        None,
    )
    assert (result.provider_contact, result.usage.records) == (ProviderContact.NONE, [])
    assert bench.gateway.calls == []
    usage = (await bench.key()).usage
    assert (usage.reserved_calls, usage.used_calls, usage.used_tokens) == (0, 0, 0)


async def test_a_host_stopping_after_a_cancel_still_releases_the_turns_reservation(
    connection: DatabaseConnection,
) -> None:
    """Sol r2 S1: taking the host offline (`ServerHost.stop`) after a turn's cancel cancelled it
    again, which cut the release of its reservation short. The turn's result goes nowhere then;
    the hub ends it for the lost host. Its reservation is still released."""
    bench = await _bench(connection, MEMBER)
    admission = Admission()
    bench.keys = cast("ServerKeyRecords", _HeldOnceReserved(bench.keys, admission))
    turn = _turn()

    async with server_host(bench.runner()) as (host, socket):
        await socket.send(_to_host("turn.start", turn.model_dump(mode="json", by_alias=True)))
        await asyncio.wait_for(admission.reached.wait(), 5)
        await socket.send(_to_host("turn.cancel", {"turn_id": turn.turn_id, "reason": "timeout"}))
        await next_from_host(socket)
        # The host stops later than the cancel, once the turn has taken that in; in one loop
        # pass both would reach the turn as one cancel.
        await asyncio.sleep(_LATER_SECONDS)
        await host.stop()
        admission.go_on.set()

        async def released() -> bool | None:
            return True if (await bench.key()).usage.reserved_calls == 0 else None

        await wait_until(released, "the turn's reservation to be released", within=5)
    assert bench.gateway.calls == []


async def test_a_cancel_that_comes_as_a_run_settles_lets_it_settle_and_report(
    connection: DatabaseConnection,
) -> None:
    """A participant's cancel reaches the host just as its run ended, or the hub sends
    `turn.cancel` again for a `turn.accepted` that crossed it (connector-protocol.md,
    Delivery). The host acks `cancelling`; the run is still charged and reported, and the
    turn's record takes the result (`cancelling → completed`)."""
    bench = await _bench(connection, MEMBER)
    settling = Admission()
    bench.keys = cast("ServerKeyRecords", _HeldWhileSettling(bench.keys, settling))
    turn = _turn()

    async with server_host(bench.runner()) as (_, socket):
        await socket.send(_to_host("turn.start", turn.model_dump(mode="json", by_alias=True)))
        accepted = await next_from_host(socket)
        await asyncio.wait_for(settling.reached.wait(), 5)
        cancel = _to_host("turn.cancel", {"turn_id": turn.turn_id, "reason": "participant"})
        await socket.send(cancel)
        acknowledged = await next_from_host(socket)
        await socket.send(cancel)
        again = await next_from_host(socket)
        settling.go_on.set()
        finished = await next_from_host(socket)

    assert [accepted["type"], acknowledged["type"], again["type"], finished["type"]] == [
        "turn.accepted",
        "turn.cancel.ack",
        "turn.cancel.ack",
        "turn.finished",
    ]
    result = TurnFinished.model_validate(finished["payload"])
    assert (result.outcome, result.agent_messages) == (
        TurnOutcome.COMPLETED,
        ["A fictional answer."],
    )
    usage = (await bench.key()).usage
    assert (usage.reserved_calls, usage.used_calls, usage.used_tokens) == (0, 2, 15 + 1000)
