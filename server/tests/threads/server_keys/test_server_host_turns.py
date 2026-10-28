"""A server host's turns: the user who caused a turn pays, with their own grant or from the
pool; the host pays for others only where the key and the Thread allow it; a turn nobody
may pay for, or without budget, is refused before any provider contact; the payer is on
every usage record (provider-routes.md PR-4 to PR-6). The gateway is a fake that records
whether GTA was asked at all; every key and value is fictional."""

from __future__ import annotations

import base64
import os
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast

import pytest
import pytest_asyncio

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import generate_uuid7
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.secret_vault import KeyVault, SealedSecret
from dmw.threads.protocol.codec import turn_input_digest
from dmw.threads.protocol.turns import InputBlock, InputPurpose, TurnStart
from dmw.threads.server_keys.grants import (
    Budget,
    GrantKind,
    GrantState,
    KeyState,
    Reservation,
    TurnParties,
)
from dmw.threads.server_keys.model import (
    GrantUsage,
    ServerKey,
    ServerKeyGrant,
    server_key_associated_data,
)
from dmw.threads.server_keys.records import MongoGrantRecords, MongoServerKeyRecords
from dmw.threads.server_keys.turns import ServerTurnRunner, TurnPolicy
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.support import at, each

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.server_keys.ports import GrantRecords

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)
ROUTE = "fictional-route"
ROUNDS = 3
HOST = str(generate_uuid7())
GUEST = str(generate_uuid7())


class FakeGateway:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.unstartable = False
        """GTA does not start: the request is never sent."""
        self.times_out = False
        """The request is sent, and the turn's time runs out before GTA answers."""

    async def call(
        self,
        method: str,
        params: dict[str, JsonValue],
        *,
        on_sent: Callable[[], None] | None = None,
        **_: object,
    ) -> JsonValue:
        self.calls.append(method)
        del params
        if self.unstartable:
            raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The server's GTA could not start.")
        if on_sent is not None:
            on_sent()
        if self.times_out:
            raise TimeoutError
        return {
            "messages": [{"role": "assistant", "content": "A fictional answer."}],
            "stop_reason": "end_turn",
            "usage": [{"input_tokens": 10, "output_tokens": 5}, {"input_tokens": None}],
        }


class RecordingChannel:
    def __init__(self) -> None:
        self.sent: list[tuple[str, dict[str, JsonValue]]] = []

    async def send(self, message_type: str, payload: dict[str, JsonValue]) -> None:
        self.sent.append((message_type, payload))

    def types(self) -> list[str]:
        return [message_type for message_type, _ in self.sent]


@dataclass
class Bench:
    connection: DatabaseConnection
    vault: KeyVault
    grants: GrantRecords
    gateway: FakeGateway
    parties: TurnParties

    def runner(self) -> ServerTurnRunner:
        async def parties(turn: TurnStart) -> TurnParties:
            del turn
            return self.parties

        return ServerTurnRunner(
            gateway=self.gateway,  # type: ignore[arg-type]
            vault=self.vault,
            keys=MongoServerKeyRecords(self.connection),
            grants=self.grants,
            parties=parties,
            policy=TurnPolicy(mcp_url=None, unknown_usage_tokens_per_call=1000),
            now=lambda: NOW,
        )

    async def grant(
        self,
        user_id: str | None,
        *,
        state: GrantState = GrantState.ACTIVE,
        budget_calls: int | None = None,
    ) -> uuid.UUID:
        grant_id = generate_uuid7()
        await self.grants.insert(
            ServerKeyGrant(
                grant_id=grant_id,
                user_id=uuid.UUID(user_id) if user_id is not None else None,
                kind=GrantKind.STANDARD if user_id is not None else GrantKind.POOL,
                state=state,
                routes=None,
                budget_calls=budget_calls,
                budget_tokens=None,
                expires_at=None,
                connector_id=generate_uuid7() if user_id is not None else None,
                device_key=SealedSecret(kek_id="x", nonce=b"", ciphertext=b"")
                if user_id is not None
                else None,
                device_public_key=base64.urlsafe_b64encode(os.urandom(32)).decode()
                if user_id is not None
                else None,
                usage=GrantUsage(period="2026-10", used_calls=0, used_tokens=0, reserved_calls=0),
                issued_by=generate_uuid7(),
                issued_at=NOW,
                updated_at=NOW,
                revision=1,
            )
        )
        return grant_id

    async def run(self) -> RecordingChannel:
        channel = RecordingChannel()
        await self.runner().run(_turn(), message_id=str(generate_uuid7()), channel=channel)
        return channel

    async def used_calls(self, grant_id: uuid.UUID) -> int:
        grant = await self.grants.find(grant_id)
        assert grant is not None
        return grant.usage.used_calls


async def _bench(
    connection: DatabaseConnection, parties: TurnParties, *, host_pays_allowed: bool = False
) -> Bench:
    vault = KeyVault(os.urandom(32))
    keys, grants = MongoServerKeyRecords(connection), MongoGrantRecords(connection)
    await keys.ensure_indexes()
    await grants.ensure_indexes()
    key_id = generate_uuid7()
    await keys.insert(
        ServerKey(
            key_id=key_id,
            route_id=ROUTE,
            api="openai_compatible",
            base_url="https://fictional.example.invalid/v1",
            trial_allowed=False,
            host_pays_allowed=host_pays_allowed,
            models=[{"model_id": "fictional-model", "display_name": "fictional-model"}],
            facts=[],
            hint="0000",
            key_fingerprint="sha256:fictional",
            sealed=vault.seal("sk-fictional-0000", server_key_associated_data(str(key_id))),
            state=KeyState.ACTIVE,
            added_by=generate_uuid7(),
            added_at=NOW,
            revoked_at=None,
        )
    )
    return Bench(connection, vault, grants, FakeGateway(), parties)


@pytest_asyncio.fixture
async def connection(tmp_path: Path) -> AsyncIterator[DatabaseConnection]:
    settings = mongo_test_settings(tmp_path)
    try:
        async with open_mongo_database_connection(settings.mongo) as opened:
            yield opened
    finally:
        release_test_database(settings)


def _turn() -> TurnStart:
    blocks = [InputBlock(purpose=InputPurpose.STEP_PROMPT, text="Annotate the fictional entry.")]
    return TurnStart.model_validate(
        {
            "turn_id": str(generate_uuid7()),
            "attempt": 1,
            "thread_id": str(generate_uuid7()),
            "project_id": str(generate_uuid7()),
            "request_entry_number": 3,
            "based_on_entry_number": 2,
            "kind": "step",
            "step_key": "annotate",
            "route": {"kind": "api_key", "route_id": ROUTE, "model_id": "fictional-model"},
            "permission_profile": "server_dmw_tools",
            "agent_session": {"mode": "fresh", "key": str(generate_uuid7())},
            "input": [block.model_dump(mode="json") for block in blocks],
            "input_digest": turn_input_digest(blocks),
            "tools": {"dmw": [], "skill_servers": [], "agent_skills": []},
            "limits": {"timeout_seconds": 60, "maximum_tool_rounds": ROUNDS},
            "mcp": {
                "url": "http://127.0.0.1:9/api/mcp",
                "token": "dmwm_fictional",
                "expires_at": "2026-10-21T13:00:00.000Z",
            },
        }
    )


def _payers(channel: RecordingChannel) -> list[object]:
    return [at(record, "payer") for record in each(channel.sent[-1][1], "usage", "records")]


async def test_a_user_without_an_active_grant_is_refused_before_any_provider_contact(
    connection: DatabaseConnection,
) -> None:
    bench = await _bench(connection, TurnParties(causer=HOST, host=HOST, thread_host_pays=False))
    await bench.grant(HOST, state=GrantState.SUSPENDED)
    channel = await bench.run()
    assert channel.types() == ["turn.rejected"]
    rejected = channel.sent[0][1]
    assert rejected["retriable"] is False
    assert at(rejected, "problem", "code") == "permission_denied"
    assert at(rejected, "problem", "details") == {"reason": "grant_inactive"}
    assert bench.gateway.calls == []


async def test_a_participant_without_a_grant_cannot_spend_the_hosts_grant(
    connection: DatabaseConnection,
) -> None:
    # The key's provider would allow it, but the Thread has not opted in.
    bench = await _bench(
        connection,
        TurnParties(causer=GUEST, host=HOST, thread_host_pays=False),
        host_pays_allowed=True,
    )
    host_grant = await bench.grant(HOST)
    channel = await bench.run()
    assert channel.types() == ["turn.rejected"]
    assert at(channel.sent[0][1], "problem", "details") == {"reason": "no_payer"}
    assert bench.gateway.calls == []
    assert await bench.used_calls(host_grant) == 0


async def test_the_pool_pays_for_a_participant_without_a_grant(
    connection: DatabaseConnection,
) -> None:
    bench = await _bench(connection, TurnParties(causer=GUEST, host=HOST, thread_host_pays=False))
    host_grant = await bench.grant(HOST)
    pool = await bench.grant(None, budget_calls=100)
    channel = await bench.run()
    assert channel.types() == ["turn.accepted", "turn.finished"]
    assert _payers(channel) == [{"kind": "pool", "user_id": None, "grant_id": str(pool)}] * 2
    assert (await bench.used_calls(pool), await bench.used_calls(host_grant)) == (2, 0)


async def test_the_host_pays_only_where_the_key_and_the_thread_allow_it(
    connection: DatabaseConnection,
) -> None:
    bench = await _bench(
        connection,
        TurnParties(causer=GUEST, host=HOST, thread_host_pays=True),
        host_pays_allowed=True,
    )
    host_grant = await bench.grant(HOST)
    channel = await bench.run()
    assert channel.types() == ["turn.accepted", "turn.finished"]
    assert _payers(channel)[0] == {"kind": "host", "user_id": HOST, "grant_id": str(host_grant)}
    assert await bench.used_calls(host_grant) == 2


async def test_a_budget_too_small_for_a_turn_stops_it_and_a_turn_is_charged_after(
    connection: DatabaseConnection,
) -> None:
    bench = await _bench(connection, TurnParties(causer=GUEST, host=HOST, thread_host_pays=False))
    own = await bench.grant(GUEST, budget_calls=ROUNDS + 1)
    first = await bench.run()
    assert first.types() == ["turn.accepted", "turn.finished"]
    finished = first.sent[-1][1]
    assert finished["outcome"] == "completed"
    assert finished["agent_messages"] == ["A fictional answer."]
    assert _payers(first)[0] == {"kind": "own", "user_id": GUEST, "grant_id": str(own)}
    charged = await bench.grants.find(own)
    assert charged is not None
    # Two calls; the second's counts are unknown and charged at the estimate, never 0.
    assert (charged.usage.used_calls, charged.usage.used_tokens) == (2, 15 + 1000)
    assert charged.usage.reserved_calls == 0

    second = await bench.run()
    assert second.types() == ["turn.rejected"]
    assert at(second.sent[0][1], "problem", "code") == "rate_limited"
    assert at(second.sent[0][1], "problem", "details") == {"reason": "server_budget_exhausted"}
    assert bench.gateway.calls == ["completion.tool_loop"]


@pytest.mark.parametrize(
    ("failure", "contact", "charged_usage"),
    [
        # It may have reached the provider with every call it reserved: it stays charged at
        # its reservation, as unknown, never 0 (Q-50; provider-loops PL-01).
        pytest.param(
            "times_out",
            "possible",
            (ROUNDS + 1, (ROUNDS + 1) * 1000, ROUNDS + 1),
            id="timed out once GTA had it",
        ),
        pytest.param("unstartable", "none", (0, 0, 0), id="GTA never started"),
    ],
)
async def test_a_turn_gta_does_not_answer_ends_and_is_charged_by_its_contact(
    connection: DatabaseConnection,
    failure: str,
    contact: str,
    charged_usage: tuple[int, int, int],
) -> None:
    bench = await _bench(connection, TurnParties(causer=GUEST, host=HOST, thread_host_pays=False))
    own = await bench.grant(GUEST)
    setattr(bench.gateway, failure, True)

    channel = await bench.run()

    assert channel.types() == ["turn.accepted", "turn.finished"]
    finished = channel.sent[-1][1]
    assert finished["outcome"] == "failed"
    assert finished["provider_contact"] == contact
    charged = await bench.grants.find(own)
    assert charged is not None
    usage = charged.usage
    assert (usage.used_calls, usage.used_tokens, usage.unknown_calls) == charged_usage
    assert usage.reserved_calls == 0


class _RaisedBeforeEachReservation:
    """Grant records an administrator changes, raising the budget, between every read of a
    grant and its reservation."""

    def __init__(self, records: GrantRecords) -> None:
        self._records = records

    def __getattr__(self, name: str) -> object:
        return getattr(self._records, name)

    async def reserve(self, grant: ServerKeyGrant, period: str, calls: int) -> Reservation:
        current = await self._records.find(grant.grant_id)
        assert current is not None
        await self._records.change_terms(
            current,
            routes=current.routes,
            budget=Budget(calls=(current.budget_calls or 0) + 1, tokens=None),
            expires_at=current.expires_at,
            now=NOW,
        )
        return await self._records.reserve(grant, period, calls)


async def test_a_grant_changing_at_every_read_refuses_the_turn_as_changed_not_exhausted(
    connection: DatabaseConnection,
) -> None:
    """Every budget would fit the turn; the runner reads the grant twice, then says why."""
    bench = await _bench(connection, TurnParties(causer=GUEST, host=HOST, thread_host_pays=False))
    own = await bench.grant(GUEST, budget_calls=ROUNDS + 1)
    bench.grants = cast("GrantRecords", _RaisedBeforeEachReservation(bench.grants))

    channel = await bench.run()

    assert channel.types() == ["turn.rejected"]
    assert at(channel.sent[0][1], "problem", "code") == "illegal_state_transition"
    assert at(channel.sent[0][1], "problem", "details") == {"reason": "server_grant_changed"}
    assert bench.gateway.calls == []
    stored = await bench.grants.find(own)
    assert stored is not None
    assert (stored.budget_calls, stored.usage.reserved_calls) == (ROUNDS + 3, 0)
