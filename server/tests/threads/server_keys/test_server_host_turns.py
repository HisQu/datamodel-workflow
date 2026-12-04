"""A server host's turns: only a member of a group the Thread's project names runs on the
server's keys, as module A answers; the turn counts as its sender's use on the key's own
budget; a turn its sender may not run, or without budget left, is refused before any
provider contact; the sender and the key are on every usage record (provider-routes.md
PR-4 to PR-6; MA-C4). The gateway is a fake that records whether GTA was asked at all; every
key and value is fictional."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, cast

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId, generate_uuid7
from dmw.kernel.secret_vault import KeyVault
from dmw.threads.protocol.codec import turn_input_digest
from dmw.threads.protocol.turns import (
    InputBlock,
    InputPurpose,
    TurnStart,
)
from dmw.threads.server_keys.budgets import Budget, KeyState, Reservation
from dmw.threads.server_keys.model import ServerKey, server_key_associated_data
from dmw.threads.server_keys.parties import TurnParties
from dmw.threads.server_keys.records import MongoServerKeyRecords
from dmw.threads.server_keys.turns import ServerTurnRunner, TurnPolicy
from tests.support import at, each

if TYPE_CHECKING:
    import uuid
    from collections.abc import Callable

    from pydantic import JsonValue

    from dmw.kernel.persistence.ports import DatabaseConnection
    from dmw.threads.server_keys.ports import ServerKeyRecords

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)
ROUTE = "fictional-route"
ROUNDS = 3
PROJECT = ProjectId.generate()
MEMBER = str(generate_uuid7())
"""In a group the project names for the keys."""
OUTSIDER = str(generate_uuid7())
"""In no such group: their turns run on their own connector."""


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


@dataclass
class FakeKeyUsers:
    """Module A's answer: who may use the keys in which project."""

    allowed: set[tuple[str, ProjectId]] = field(default_factory=set)

    async def may_use(self, user_id: UserId, project_id: ProjectId) -> bool:
        return (str(user_id), project_id) in self.allowed

    async def everyone(self) -> frozenset[UserId]:
        return frozenset(UserId.parse(user) for user, _ in self.allowed)


class RecordingChannel:
    def __init__(self, start: str) -> None:
        self.start = start
        """The `turn.start` frame's message ID."""
        self.sent: list[tuple[str, dict[str, JsonValue]]] = []
        self.answered: list[str | None] = []

    async def send(
        self, message_type: str, payload: dict[str, JsonValue], *, in_reply_to: str | None = None
    ) -> None:
        self.sent.append((message_type, payload))
        self.answered.append(in_reply_to)

    def types(self) -> list[str]:
        return [message_type for message_type, _ in self.sent]


class Admission:
    """Holds a turn's admission at one of its steps until the test lets it go on."""

    def __init__(self) -> None:
        self.reached = asyncio.Event()
        self.go_on = asyncio.Event()

    async def hold(self) -> None:
        self.reached.set()
        await self.go_on.wait()


@dataclass
class Bench:
    vault: KeyVault
    keys: ServerKeyRecords
    key_id: uuid.UUID
    gateway: FakeGateway
    causer: str
    users: FakeKeyUsers = field(default_factory=lambda: FakeKeyUsers({(MEMBER, PROJECT)}))
    asking_module_a: Admission | None = None
    """Holds the admission while module A is asked who caused the turn."""

    def runner(self) -> ServerTurnRunner:
        async def parties(turn: TurnStart) -> TurnParties:
            del turn
            if self.asking_module_a is not None:
                await self.asking_module_a.hold()
            return TurnParties(causer=self.causer, project_id=PROJECT)

        return ServerTurnRunner(
            gateway=self.gateway,  # type: ignore[arg-type]
            vault=self.vault,
            keys=self.keys,
            users=self.users,
            parties=parties,
            policy=TurnPolicy(mcp_url=None, unknown_usage_tokens_per_call=1000),
            now=lambda: NOW,
        )

    async def run(self) -> RecordingChannel:
        """One turn nobody cancels."""
        channel = RecordingChannel(str(generate_uuid7()))
        await self.runner().run(
            _turn(), message_id=channel.start, channel=channel, cancel=asyncio.Event()
        )
        return channel

    async def key(self) -> ServerKey:
        key = await self.keys.find(self.key_id)
        assert key is not None
        return key


async def _bench(
    connection: DatabaseConnection, causer: str, *, budget_calls: int | None = None
) -> Bench:
    vault = KeyVault(os.urandom(32))
    keys = MongoServerKeyRecords(connection)
    await keys.ensure_indexes()
    key_id = generate_uuid7()
    await keys.insert(
        ServerKey(
            key_id=key_id,
            route_id=ROUTE,
            api="openai_compatible",
            base_url="https://fictional.example.invalid/v1",
            models=[{"model_id": "fictional-model", "display_name": "fictional-model"}],
            facts=[],
            hint="0000",
            key_fingerprint="sha256:fictional",
            sealed=vault.seal("sk-fictional-0000", server_key_associated_data(str(key_id))),
            state=KeyState.ACTIVE,
            added_by=generate_uuid7(),
            added_at=NOW,
            revoked_at=None,
            budget_calls=budget_calls,
            budget_tokens=None,
        )
    )
    return Bench(vault, keys, key_id, FakeGateway(), causer)


def _turn() -> TurnStart:
    blocks = [InputBlock(purpose=InputPurpose.STEP_PROMPT, text="Annotate the fictional entry.")]
    return TurnStart.model_validate(
        {
            "turn_id": str(generate_uuid7()),
            "attempt": 1,
            "thread_id": str(generate_uuid7()),
            "project_id": str(PROJECT),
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


async def test_a_sender_in_no_named_group_is_refused_before_any_provider_contact(
    connection: DatabaseConnection,
) -> None:
    """Johannes, 2026-10-28: "only users that were added in the project settings to a group
    … can use the Server"; a participant's turn on the host's server key is theirs."""
    bench = await _bench(connection, OUTSIDER)

    channel = await bench.run()

    assert channel.types() == ["turn.rejected"]
    # Only an answer to the newest `turn.start` moves the turn (connector-protocol, Delivery).
    assert channel.answered == [channel.start]
    rejected = channel.sent[0][1]
    assert rejected["retriable"] is False
    assert at(rejected, "problem", "code") == "permission_denied"
    assert at(rejected, "problem", "details") == {"reason": "not_a_server_key_user"}
    assert bench.gateway.calls == []
    assert (await bench.key()).usage.used_calls == 0


async def test_a_members_turn_counts_as_theirs_on_the_keys_budget_and_stops_at_it(
    connection: DatabaseConnection,
) -> None:
    bench = await _bench(connection, MEMBER, budget_calls=ROUNDS + 1)

    first = await bench.run()

    assert first.types() == ["turn.accepted", "turn.finished"]
    assert first.answered[0] == first.start, "the acceptance answers its start"
    finished = first.sent[-1][1]
    assert finished["outcome"] == "completed"
    assert finished["agent_messages"] == ["A fictional answer."]
    assert _payers(first) == [{"user_id": MEMBER, "key_id": str(bench.key_id)}] * 2
    charged = await bench.key()
    # Two calls; the second's counts are unknown and charged at the estimate, never 0.
    assert (charged.usage.used_calls, charged.usage.used_tokens) == (2, 15 + 1000)
    assert charged.usage.reserved_calls == 0

    second = await bench.run()
    assert second.types() == ["turn.rejected"]
    assert at(second.sent[0][1], "problem", "code") == "rate_limited"
    assert at(second.sent[0][1], "problem", "details") == {"reason": "server_budget_exhausted"}
    assert bench.gateway.calls == ["completion.tool_loop"]


async def test_a_revoked_key_refuses_the_turn(connection: DatabaseConnection) -> None:
    bench = await _bench(connection, MEMBER)
    assert await bench.keys.revoke(await bench.key(), NOW)

    channel = await bench.run()

    assert channel.types() == ["turn.rejected"]
    assert at(channel.sent[0][1], "problem", "details") == {"reason": "key_revoked"}
    assert bench.gateway.calls == []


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
    bench = await _bench(connection, MEMBER)
    setattr(bench.gateway, failure, True)

    channel = await bench.run()

    assert channel.types() == ["turn.accepted", "turn.finished"]
    finished = channel.sent[-1][1]
    assert finished["outcome"] == "failed"
    assert finished["provider_contact"] == contact
    usage = (await bench.key()).usage
    assert (usage.used_calls, usage.used_tokens, usage.unknown_calls) == charged_usage
    assert usage.reserved_calls == 0


# Spec: CN-11, F133 (Johannes, 25 Nov 14:16): a turn past its time limit names the limit, as the
# connector's turns do, so the Run says it and what to do.
async def test_a_turn_past_its_time_limit_names_the_limit(connection: DatabaseConnection) -> None:
    bench = await _bench(connection, MEMBER)
    bench.gateway.times_out = True

    channel = await bench.run()

    problem = at(channel.sent[-1][1], "problem")
    assert at(problem, "code") == "turn_timed_out"
    assert at(problem, "details") == {"timeout_seconds": 60}


class _RaisedBeforeEachReservation:
    """Key records an administrator changes, raising the budget, between every read of the
    key and its reservation."""

    def __init__(self, records: ServerKeyRecords) -> None:
        self._records = records

    def __getattr__(self, name: str) -> object:
        return getattr(self._records, name)

    async def reserve(self, key: ServerKey, period: str, calls: int) -> Reservation:
        current = await self._records.find(key.key_id)
        assert current is not None
        await self._records.change_budget(
            current, Budget(calls=(current.budget_calls or 0) + 1, tokens=None)
        )
        return await self._records.reserve(key, period, calls)


async def test_a_key_changing_at_every_read_refuses_the_turn_as_changed_not_exhausted(
    connection: DatabaseConnection,
) -> None:
    """Every budget would fit the turn; the runner reads the key twice, then says why."""
    bench = await _bench(connection, MEMBER, budget_calls=ROUNDS + 1)
    bench.keys = cast("ServerKeyRecords", _RaisedBeforeEachReservation(bench.keys))

    channel = await bench.run()

    assert channel.types() == ["turn.rejected"]
    assert at(channel.sent[0][1], "problem", "code") == "illegal_state_transition"
    assert at(channel.sent[0][1], "problem", "details") == {"reason": "server_key_changed"}
    assert bench.gateway.calls == []
    stored = await bench.key()
    assert (stored.budget_calls, stored.usage.reserved_calls) == (ROUNDS + 3, 0)
