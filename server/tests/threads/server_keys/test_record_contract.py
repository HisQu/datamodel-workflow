"""What every store of server keys and grants keeps (`server_keys/ports.py`): one active key
per route, one open grant per user, and a budget two turns cannot both overdraw. Each case
runs against every adapter in `STORES`. Fictional keys and people only."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.kernel.ids import generate_uuid7
from dmw.threads.server_keys.grants import GrantKind, GrantState, KeyState
from dmw.threads.server_keys.model import GrantUsage, ServerKey, ServerKeyGrant
from dmw.threads.server_keys.records import MongoGrantRecords, MongoServerKeyRecords
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings

if TYPE_CHECKING:
    import uuid
    from collections.abc import AsyncIterator, Callable
    from contextlib import AbstractAsyncContextManager
    from pathlib import Path

    from dmw.threads.server_keys.ports import GrantRecords, ServerKeyRecords

pytestmark = pytest.mark.asyncio

NOW: Final = datetime(2026, 10, 28, 12, 0, tzinfo=UTC)
PERIOD: Final = "2026-10"


@dataclass(frozen=True, slots=True)
class _Stores:
    keys: ServerKeyRecords
    grants: GrantRecords


@asynccontextmanager
async def _mongo(tmp_path: Path) -> AsyncIterator[_Stores]:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        yield _Stores(MongoServerKeyRecords(connection), MongoGrantRecords(connection))


STORES: Final = (pytest.param(_mongo, id="mongo", marks=pytest.mark.mongo_integration),)


@pytest_asyncio.fixture(params=STORES)
async def stores(request: pytest.FixtureRequest, tmp_path: Path) -> AsyncIterator[_Stores]:
    opened: Callable[[Path], AbstractAsyncContextManager[_Stores]] = request.param
    async with opened(tmp_path) as opened_stores:
        await opened_stores.keys.ensure_indexes()
        await opened_stores.grants.ensure_indexes()
        yield opened_stores


def _key(route_id: str) -> ServerKey:
    return ServerKey(
        key_id=generate_uuid7(),
        route_id=route_id,
        api="openai_compatible",
        base_url="https://example.invalid/v1",
        trial_allowed=False,
        models=[],
        facts=[],
        hint="abcd",
        key_fingerprint="fictional",
        sealed=None,
        state=KeyState.ACTIVE,
        added_by=generate_uuid7(),
        added_at=NOW,
        revoked_at=None,
    )


def _grant(user_id: uuid.UUID, *, budget_calls: int | None) -> ServerKeyGrant:
    return ServerKeyGrant(
        grant_id=generate_uuid7(),
        user_id=user_id,
        kind=GrantKind.STANDARD,
        state=GrantState.ACTIVE,
        routes=None,
        budget_calls=budget_calls,
        budget_tokens=None,
        expires_at=None,
        connector_id=None,
        device_key=None,
        device_public_key=None,
        usage=GrantUsage(period=PERIOD, used_calls=0, used_tokens=0, reserved_calls=0),
        issued_by=generate_uuid7(),
        issued_at=NOW,
        updated_at=NOW,
        revision=1,
    )


async def test_a_route_has_one_active_key_and_a_key_reads_back_as_written(
    stores: _Stores,
) -> None:
    first, second = _key("fictional-route"), _key("fictional-route")

    written = await asyncio.gather(stores.keys.insert(first), stores.keys.insert(second))

    assert sorted(written) == [False, True]
    kept = first if written[0] else second
    assert await stores.keys.active_by_route("fictional-route") == kept
    assert await stores.keys.find(kept.key_id) == kept


async def test_a_user_has_one_open_grant(stores: _Stores) -> None:
    person = generate_uuid7()
    first, second = _grant(person, budget_calls=5), _grant(person, budget_calls=9)

    written = await asyncio.gather(stores.grants.insert(first), stores.grants.insert(second))

    assert sorted(written) == [False, True]
    kept = first if written[0] else second
    assert await stores.grants.open_of_user(person) == kept


async def test_of_two_turns_wanting_the_last_calls_one_gets_them(stores: _Stores) -> None:
    grant = _grant(generate_uuid7(), budget_calls=3)
    await stores.grants.insert(grant)

    reserved = await asyncio.gather(
        stores.grants.reserve(grant, PERIOD, 2), stores.grants.reserve(grant, PERIOD, 2)
    )

    assert sorted(reserved) == [False, True]
    stored = await stores.grants.find(grant.grant_id)
    assert stored is not None
    assert stored.usage.reserved_calls == 2
