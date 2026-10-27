"""A connection's tokens under concurrency (ADR-0035 D8): a refusal of an older token pair
never marks a newer one, and a revocation waits for a publication that holds the grant."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio
from pydantic import SecretStr

from dmw.accounts.external_connections.credentials import ConnectionCredentials
from dmw.accounts.external_connections.model import (
    ConnectionOwnerKind,
    ExternalConnection,
    ExternalConnectionId,
    ExternalConnectionState,
    TokenSet,
    UpstreamAccount,
)
from dmw.accounts.persistence.storage import AccountsStorage
from dmw.kernel.ids import UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.secret_vault import KeyVault

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.accounts.external_connections.records import ExternalConnectionRecords
    from dmw.kernel.config import DmwSettings
    from tests.accounts.support import ControlledClock

pytestmark = pytest.mark.mongo_integration


def _credentials(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> ConnectionCredentials:
    return ConnectionCredentials(records=records, vault=KeyVault(os.urandom(32)), clock=clock)


def _tokens(name: str) -> TokenSet:
    return TokenSet(
        access_token=SecretStr(f"ghu_fictional_{name}"),
        access_expires_at=datetime.now(UTC) + timedelta(hours=8),
        refresh_token=SecretStr(f"ghr_fictional_{name}"),
        refresh_expires_at=None,
    )


@pytest_asyncio.fixture
async def records(mongo_accounts_settings: DmwSettings) -> AsyncIterator[ExternalConnectionRecords]:
    async with open_mongo_database_connection(mongo_accounts_settings.mongo) as connection:
        storage = AccountsStorage(connection)
        await storage.ensure_ready()
        yield storage.external_connections


async def _connected(
    records: ExternalConnectionRecords, credentials: ConnectionCredentials, clock: ControlledClock
) -> ExternalConnection:
    connection = ExternalConnection(
        id=ExternalConnectionId.generate(),
        provider_kind="github",
        provider_instance="github.example.invalid",
        owner_kind=ConnectionOwnerKind.PERSON,
        owner_user_id=UserId.generate(),
        account=UpstreamAccount("4711", "fictional-octo"),
        state=ExternalConnectionState.ACTIVE,
        revision=0,
        generation=0,
        connected_at=clock.now(),
        access_expires_at=None,
        refresh_expires_at=None,
        remote_revocation=None,
    )
    sealed = credentials.seal(connection.id, _tokens("first"))
    assert await records.insert_connection(connection, sealed, now=clock.now())
    return connection


@pytest.mark.asyncio
async def test_a_refusal_of_an_older_pair_leaves_the_refreshed_connection_active(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = ConnectionCredentials(
        records=records, vault=KeyVault(os.urandom(32)), clock=clock
    )
    old = await _connected(records, credentials, clock)
    refreshed = await records.replace_tokens(
        old, credentials.seal(old.id, _tokens("second")), now=clock.now()
    )
    assert refreshed is not None

    # A late 401 for the first pair arrives after the refresh wrote the second.
    await credentials.refuse(old)

    current = await records.connection(old.id)
    assert current is not None
    assert current.connection.state is ExternalConnectionState.ACTIVE
    opened = credentials.open(current)
    assert opened is not None
    assert opened.access_token.get_secret_value() == "ghu_fictional_second"

    await credentials.refuse(current.connection)
    refused = await records.connection(old.id)
    assert refused is not None
    assert refused.connection.state is ExternalConnectionState.NEEDS_RECONNECT


@pytest.mark.asyncio
async def test_a_revocation_waits_for_a_publication_holding_the_grant(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = ConnectionCredentials(
        records=records, vault=KeyVault(os.urandom(32)), clock=clock
    )
    connection = await _connected(records, credentials, clock)

    async with credentials.grant_lock(connection.id):
        revocation = asyncio.create_task(credentials.revoke_locally(connection, None))
        await asyncio.sleep(0.2)
        assert not revocation.done()
        during = await records.connection(connection.id)
        assert during is not None
        assert during.connection.state is ExternalConnectionState.ACTIVE
    await revocation

    after = await records.connection(connection.id)
    assert after is not None
    assert after.connection.state is ExternalConnectionState.REVOKED
    assert after.connection.generation == 1
    assert after.tokens is None


@pytest.mark.asyncio
async def test_reconnecting_with_another_account_ends_every_older_lease(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = _credentials(records, clock)
    connection = await _connected(records, credentials, clock)
    sealed = credentials.seal(connection.id, _tokens("other"))

    same = await records.reconnect(
        connection,
        account=connection.account,
        state=ExternalConnectionState.ACTIVE,
        tokens=sealed,
        now=clock.now(),
    )
    assert same is not None
    assert same.connection.generation == 0
    other = await records.reconnect(
        same.connection,
        account=UpstreamAccount("4712", "another-fictional-octo"),
        state=ExternalConnectionState.ACTIVE,
        tokens=sealed,
        now=clock.now(),
    )
    assert other is not None
    assert other.connection.generation == 1
