"""What every store of server keys and server hosts keeps (`server_keys/ports.py`): one
active key per route, one server host per person, and a key's budget two turns cannot both
overdraw. Each case runs against every adapter in `STORES`. Fictional keys and people only."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.kernel.ids import generate_uuid7
from dmw.kernel.secret_vault import SealedSecret
from dmw.threads.server_keys.budgets import Budget, KeyState, Reservation, Settlement
from dmw.threads.server_keys.model import KeyUsage, ServerHostRecord, ServerKey
from dmw.threads.server_keys.records import (
    KEYS_COLLECTION_NAME,
    MongoServerHostRecords,
    MongoServerKeyRecords,
)
from tests.content.mongo_support import mongo_test_connection, mongo_test_settings

if TYPE_CHECKING:
    import uuid
    from collections.abc import AsyncIterator, Callable
    from contextlib import AbstractAsyncContextManager
    from pathlib import Path

    from dmw.threads.server_keys.ports import ServerHostRecords, ServerKeyRecords

pytestmark = pytest.mark.asyncio

NOW: Final = datetime(2026, 10, 28, 12, 0, tzinfo=UTC)
PERIOD: Final = "2026-10"


@dataclass(frozen=True, slots=True)
class _Stores:
    keys: ServerKeyRecords
    hosts: ServerHostRecords


@asynccontextmanager
async def _mongo(tmp_path: Path) -> AsyncIterator[_Stores]:
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        yield _Stores(MongoServerKeyRecords(connection), MongoServerHostRecords(connection))


STORES: Final = (pytest.param(_mongo, id="mongo", marks=pytest.mark.mongo_integration),)


@pytest_asyncio.fixture(params=STORES)
async def stores(request: pytest.FixtureRequest, tmp_path: Path) -> AsyncIterator[_Stores]:
    opened: Callable[[Path], AbstractAsyncContextManager[_Stores]] = request.param
    async with opened(tmp_path) as opened_stores:
        await opened_stores.keys.ensure_indexes()
        await opened_stores.hosts.ensure_indexes()
        yield opened_stores


def _key(
    route_id: str = "fictional-route",
    *,
    budget_calls: int | None = None,
    period: str = PERIOD,
    used_calls: int = 0,
) -> ServerKey:
    return ServerKey(
        key_id=generate_uuid7(),
        route_id=route_id,
        api="openai_compatible",
        base_url="https://example.invalid/v1",
        models=[],
        facts=[],
        hint="abcd",
        key_fingerprint="fictional",
        sealed=None,
        state=KeyState.ACTIVE,
        added_by=generate_uuid7(),
        added_at=NOW,
        revoked_at=None,
        budget_calls=budget_calls,
        budget_tokens=None,
        usage=KeyUsage(period=period, used_calls=used_calls, used_tokens=0, reserved_calls=0),
    )


def _host(user_id: uuid.UUID) -> ServerHostRecord:
    return ServerHostRecord(
        user_id=user_id,
        connector_id=generate_uuid7(),
        device_key=SealedSecret(kek_id="fictional", nonce=b"0" * 12, ciphertext=b"fictional"),
        device_public_key="fictional",
        paired_at=NOW,
    )


async def test_a_route_has_one_active_key_and_a_key_reads_back_as_written(
    stores: _Stores,
) -> None:
    first, second = _key(), _key()

    written = await asyncio.gather(stores.keys.insert(first), stores.keys.insert(second))

    assert sorted(written) == [False, True]
    kept = first if written[0] else second
    assert await stores.keys.active_by_route("fictional-route") == kept
    assert await stores.keys.find(kept.key_id) == kept


async def test_a_person_has_one_server_host(stores: _Stores) -> None:
    person = generate_uuid7()
    first, second = _host(person), _host(person)

    written = await asyncio.gather(stores.hosts.insert(first), stores.hosts.insert(second))

    assert sorted(written) == [False, True]
    kept = first if written[0] else second
    assert await stores.hosts.list_all() == [kept]
    assert await stores.hosts.of_connector(kept.connector_id) == kept


async def test_a_host_is_replaced_only_from_the_connector_it_still_has(stores: _Stores) -> None:
    person = generate_uuid7()
    first, second, third = _host(person), _host(person), _host(person)
    await stores.hosts.insert(first)

    replaced = await asyncio.gather(
        stores.hosts.replace(second, previous=first.connector_id),
        stores.hosts.replace(third, previous=first.connector_id),
    )

    assert sorted(replaced) == [False, True]
    kept = second if replaced[0] else third
    assert await stores.hosts.list_all() == [kept]
    assert await stores.hosts.of_connector(first.connector_id) is None


async def test_of_two_turns_wanting_the_last_calls_one_gets_them(stores: _Stores) -> None:
    key = _key(budget_calls=3)
    await stores.keys.insert(key)

    reserved = await asyncio.gather(
        stores.keys.reserve(key, PERIOD, 2), stores.keys.reserve(key, PERIOD, 2)
    )

    assert sorted(reserved) == [Reservation.OVER_BUDGET, Reservation.RESERVED]
    stored = await stores.keys.find(key.key_id)
    assert stored is not None
    assert stored.usage.reserved_calls == 2


@pytest.mark.parametrize("read_in", ["2026-10", "2026-09"], ids=["same period", "new period"])
async def test_a_reservation_on_a_budget_read_before_it_changed_reserves_nothing(
    stores: _Stores, read_in: str
) -> None:
    """Admission read the key; once its budget changes, the reservation must be made on the
    new one."""
    read = _key(budget_calls=10, period=read_in)
    await stores.keys.insert(read)
    changed = await stores.keys.change_budget(read, Budget(calls=1, tokens=None))
    assert changed is not None

    reservation = await stores.keys.reserve(read, PERIOD, 2)

    assert reservation is Reservation.KEY_CHANGED
    stored = await stores.keys.find(read.key_id)
    assert stored is not None
    assert (stored.budget_calls, stored.usage.reserved_calls) == (1, 0)
    assert await stores.keys.reserve(stored, PERIOD, 2) is Reservation.OVER_BUDGET


async def test_a_revoked_key_reserves_nothing(stores: _Stores) -> None:
    key = _key()
    await stores.keys.insert(key)
    assert await stores.keys.revoke(key, NOW)

    assert await stores.keys.reserve(key, PERIOD, 1) is Reservation.KEY_CHANGED
    stored = await stores.keys.find(key.key_id)
    assert stored is not None
    assert (stored.state, stored.sealed, stored.usage.reserved_calls) == (KeyState.REVOKED, None, 0)
    assert await stores.keys.change_budget(stored, Budget(calls=5, tokens=None)) is None


async def test_a_period_never_moves_back(stores: _Stores) -> None:
    """A turn whose time is behind the key's period, or whose read of the key is, finds the
    key changed; the counters of the later period stay."""
    spent = _key(budget_calls=2, used_calls=2)
    await stores.keys.insert(spent)
    stale = spent.model_copy(
        update={"usage": spent.usage.model_copy(update={"period": "2026-09", "used_calls": 0})}
    )

    from_an_earlier_time = await stores.keys.reserve(spent, "2026-09", 1)
    from_an_earlier_read = await stores.keys.reserve(stale, "2026-09", 1)

    assert from_an_earlier_time is Reservation.KEY_CHANGED
    assert from_an_earlier_read is Reservation.KEY_CHANGED
    stored = await stores.keys.find(spent.key_id)
    assert stored is not None
    assert (stored.usage.period, stored.usage.used_calls, stored.usage.reserved_calls) == (
        PERIOD,
        2,
        0,
    )


async def test_a_new_month_starts_its_counters_afresh(stores: _Stores) -> None:
    spent = _key(budget_calls=2, period="2026-09", used_calls=2)
    await stores.keys.insert(spent)

    assert await stores.keys.reserve(spent, PERIOD, 2) is Reservation.RESERVED

    stored = await stores.keys.find(spent.key_id)
    assert stored is not None
    assert (stored.usage.period, stored.usage.used_calls, stored.usage.reserved_calls) == (
        PERIOD,
        0,
        2,
    )


async def test_calls_a_settled_turn_freed_since_the_read_are_reserved(stores: _Stores) -> None:
    """The budget is judged on the counters as they are when the reservation is made, not as
    they were read."""
    key = _key(budget_calls=3)
    await stores.keys.insert(key)
    assert await stores.keys.reserve(key, PERIOD, 2) is Reservation.RESERVED
    read = await stores.keys.find(key.key_id)
    assert read is not None
    await stores.keys.settle(
        key.key_id, reserved_calls=2, settlement=Settlement(calls=1, tokens=10, unknown_calls=0)
    )

    assert await stores.keys.reserve(read, PERIOD, 2) is Reservation.RESERVED
    stored = await stores.keys.find(key.key_id)
    assert stored is not None
    assert (stored.usage.used_calls, stored.usage.reserved_calls) == (1, 2)


@pytest.mark.mongo_integration
async def test_a_key_stored_before_budgets_moved_onto_keys_reserves_once_ready(
    tmp_path: Path,
) -> None:
    """A key written before 28 Oct 2026 has no counters and no revision in the store."""
    async with mongo_test_connection(mongo_test_settings(tmp_path)) as connection:
        keys = MongoServerKeyRecords(connection)
        stored = _key()
        await keys.insert(stored)
        await connection.document_collection(KEYS_COLLECTION_NAME).update_one(
            {"_id": stored.key_id},
            {"$unset": {"revision": "", "usage": ""}, "$set": {"trial_allowed": False}},
        )

        await keys.ensure_indexes()

        read = await keys.find(stored.key_id)
        assert read is not None
        assert await keys.reserve(read, PERIOD, 1) is Reservation.RESERVED
        assert await keys.change_budget(read, Budget(calls=5, tokens=None)) is not None
