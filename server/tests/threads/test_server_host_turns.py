"""A server host's turns: refused before any provider contact without an active grant or
budget, charged after (provider-routes.md PR-4, PR-5). The gateway is a fake that records
whether GTA was asked at all; every key and value is fictional."""

from __future__ import annotations

import base64
import os
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.threads.connector_hub.protocol.codec import turn_input_digest
from dmw.threads.connector_hub.protocol.turns import InputBlock, InputPurpose, TurnStart
from dmw.threads.server_host.grants import GrantKind, GrantState, KeyState
from dmw.threads.server_host.records import (
    GrantRecords,
    ServerKeyRecords,
    StoredGrant,
    StoredSealed,
    StoredServerKey,
    StoredUsage,
)
from dmw.threads.server_host.turns import ServerTurnRunner, TurnPolicy
from dmw.threads.server_host.vault import KeyVault, server_key_associated_data
from tests.content.mongo_support import (
    THREADS_TEST_DATABASE_PREFIX,
    drop_test_database,
    mongo_test_settings,
)
from tests.support import at

if TYPE_CHECKING:
    import uuid
    from collections.abc import AsyncIterator
    from pathlib import Path

    from pydantic import JsonValue

    from dmw.kernel.persistence.ports import DatabaseConnection

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)
ROUTE = "fictional-route"
ROUNDS = 3


class FakeGateway:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def call(self, method: str, params: dict[str, JsonValue], **_: object) -> JsonValue:
        self.calls.append(method)
        del params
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


@pytest_asyncio.fixture
async def connection(tmp_path: Path) -> AsyncIterator[DatabaseConnection]:
    settings = mongo_test_settings(tmp_path, database_prefix=THREADS_TEST_DATABASE_PREFIX)
    try:
        async with open_mongo_database_connection(settings.mongo) as opened:
            yield opened
    finally:
        drop_test_database(settings)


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


async def _setup(
    connection: DatabaseConnection, *, state: GrantState, budget_calls: int | None
) -> tuple[ServerTurnRunner, FakeGateway, GrantRecords, uuid.UUID]:
    vault = KeyVault(os.urandom(32))
    keys, grants = ServerKeyRecords(connection), GrantRecords(connection)
    await keys.ensure_indexes()
    await grants.ensure_indexes()
    key_id = generate_uuid7()
    await keys.insert(
        StoredServerKey(
            key_id=key_id,
            route_id=ROUTE,
            api="openai_compatible",
            base_url="https://fictional.example.invalid/v1",
            trial_allowed=False,
            models=[{"model_id": "fictional-model", "display_name": "fictional-model"}],
            facts=[],
            hint="0000",
            key_fingerprint="sha256:fictional",
            sealed=StoredSealed.of(
                vault.seal("sk-fictional-0000", server_key_associated_data(str(key_id)))
            ),
            state=KeyState.ACTIVE,
            added_by=generate_uuid7(),
            added_at=NOW,
            revoked_at=None,
        )
    )
    grant_id = generate_uuid7()
    await grants.insert(
        StoredGrant(
            grant_id=grant_id,
            user_id=generate_uuid7(),
            kind=GrantKind.STANDARD,
            state=state,
            routes=None,
            budget_calls=budget_calls,
            budget_tokens=None,
            expires_at=None,
            connector_id=generate_uuid7(),
            device_key=StoredSealed(kek_id="x", nonce="", ciphertext=""),
            device_public_key=base64.urlsafe_b64encode(os.urandom(32)).decode(),
            usage=StoredUsage(period="2026-10", used_calls=0, used_tokens=0, reserved_calls=0),
            issued_by=generate_uuid7(),
            issued_at=NOW,
            updated_at=NOW,
            revision=1,
        )
    )
    gateway = FakeGateway()
    runner = ServerTurnRunner(
        gateway=gateway,  # type: ignore[arg-type]
        vault=vault,
        keys=keys,
        grants=grants,
        policy=TurnPolicy(mcp_url=None, unknown_usage_tokens_per_call=1000),
        now=lambda: NOW,
    )
    return runner, gateway, grants, grant_id


async def test_a_user_without_an_active_grant_is_refused_before_any_provider_contact(
    connection: DatabaseConnection,
) -> None:
    runner, gateway, _, grant_id = await _setup(
        connection, state=GrantState.SUSPENDED, budget_calls=None
    )
    channel = RecordingChannel()
    await runner.run(_turn(), message_id=str(generate_uuid7()), grant_id=grant_id, channel=channel)
    assert channel.types() == ["turn.rejected"]
    rejected = channel.sent[0][1]
    assert rejected["retriable"] is False
    assert at(rejected, "problem", "code") == "permission_denied"
    assert at(rejected, "problem", "details") == {"reason": "grant_inactive"}
    assert gateway.calls == []


async def test_a_budget_too_small_for_a_turn_stops_it_and_a_turn_is_charged_after(
    connection: DatabaseConnection,
) -> None:
    runner, gateway, grants, grant_id = await _setup(
        connection, state=GrantState.ACTIVE, budget_calls=ROUNDS + 1
    )
    first = RecordingChannel()
    await runner.run(_turn(), message_id=str(generate_uuid7()), grant_id=grant_id, channel=first)
    assert first.types() == ["turn.accepted", "turn.finished"]
    finished = first.sent[-1][1]
    assert finished["outcome"] == "completed"
    assert finished["agent_messages"] == ["A fictional answer."]
    charged = await grants.find(grant_id)
    assert charged is not None
    # Two calls; the second's counts are unknown and charged at the estimate, never 0.
    assert (charged.usage.used_calls, charged.usage.used_tokens) == (2, 15 + 1000)
    assert charged.usage.reserved_calls == 0

    second = RecordingChannel()
    await runner.run(_turn(), message_id=str(generate_uuid7()), grant_id=grant_id, channel=second)
    assert second.types() == ["turn.rejected"]
    assert at(second.sent[0][1], "problem", "code") == "rate_limited"
    assert at(second.sent[0][1], "problem", "details") == {"reason": "server_budget_exhausted"}
    assert gateway.calls == ["completion.tool_loop"]
