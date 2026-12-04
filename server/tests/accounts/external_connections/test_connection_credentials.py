"""A connection under concurrency (ADR-0035 D8): a refusal of an older token pair never
marks a newer one; a revocation waits for a publication that holds the connection's lock; a
refresh the caller abandons still stores the pair the provider rotated; a binding checked
before an account switch is not stored after it; a failed switch keeps what was bound."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest
import pytest_asyncio
from pydantic import SecretStr

from dmw.accounts.external_connections.credentials import ConnectionCredentials
from dmw.accounts.external_connections.model import (
    AuthorizedAccount,
    BindingState,
    ConnectionOwnerKind,
    ExternalConnection,
    ExternalConnectionId,
    ExternalConnectionState,
    ProviderCapabilities,
    RemoteRevocation,
    RepositoryBinding,
    RepositoryBindingId,
    RepositoryLocator,
    TokenSet,
    UpstreamAccount,
)
from dmw.accounts.persistence.storage import MongoAccountRecords
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.secret_vault import KeyVault
from tests.accounts.support import signal_acquire_attempt

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from dmw.accounts.external_connections.model import StoredConnection
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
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
        storage = MongoAccountRecords(connection)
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
    records: ExternalConnectionRecords, clock: ControlledClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    credentials = ConnectionCredentials(
        records=records, vault=KeyVault(os.urandom(32)), clock=clock
    )
    connection = await _connected(records, credentials, clock)

    async with credentials.lock(connection.id):
        attempted, _ = signal_acquire_attempt(credentials.lock(connection.id), monkeypatch)
        revocation = asyncio.create_task(credentials.disconnect(connection.id, None))
        # Await disconnect's attempt to acquire the held grant lock.
        await asyncio.wait_for(attempted.wait(), 10)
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


@dataclass
class _HeldRefresh:
    """A provider whose refresh waits until released, as a slow provider would."""

    started: asyncio.Event = field(default_factory=asyncio.Event)
    release: asyncio.Event = field(default_factory=asyncio.Event)
    kind: str = "github"
    capabilities: ProviderCapabilities = field(
        default_factory=lambda: ProviderCapabilities(
            refresh=True, revoke=True, repository_access=True
        )
    )

    async def refresh(self, tokens: TokenSet) -> TokenSet:
        del tokens
        self.started.set()
        await self.release.wait()
        return _tokens("rotated")

    revoked: list[str] = field(default_factory=list)
    """The access tokens a revocation was asked with."""
    revoke_started: asyncio.Event = field(default_factory=asyncio.Event)
    revoke_release: asyncio.Event | None = None

    async def revoke(self, tokens: TokenSet) -> RemoteRevocation:
        self.revoke_started.set()
        if self.revoke_release is not None:
            await self.revoke_release.wait()
        self.revoked.append(tokens.access_token.get_secret_value())
        return RemoteRevocation.REVOKED

    async def release_access(self, repository_ids: frozenset[str]) -> None:
        del repository_ids


async def _tokens_of(stored: StoredConnection, tokens: TokenSet) -> TokenSet:
    del stored
    return tokens


def _binding(connection: ExternalConnection, clock: ControlledClock) -> RepositoryBinding:
    return RepositoryBinding(
        id=RepositoryBindingId.generate(),
        connection_id=connection.id,
        project_id=ProjectId.generate(),
        repository=RepositoryLocator("https://github.example.invalid", "hisqu", "letters"),
        repository_id="9000",
        consented_by=connection.owner_user_id,
        consented_at=clock.now(),
        state=BindingState.ACTIVE,
    )


@pytest.mark.asyncio
async def test_a_cancelled_refresh_still_stores_the_pair_the_provider_rotated(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = _credentials(records, clock)
    connection = await _connected(records, credentials, clock)
    stored = await records.connection(connection.id)
    assert stored is not None
    due = await records.replace_tokens(
        connection,
        credentials.seal(
            connection.id,
            TokenSet(
                SecretStr("ghu_fictional_due"), clock.now(), SecretStr("ghr_fictional_due"), None
            ),
        ),
        now=clock.now(),
    )
    assert due is not None
    provider = _HeldRefresh()

    caller = asyncio.create_task(
        credentials.use(due.connection.id, provider, _tokens_of)  # type: ignore[arg-type]
    )
    await provider.started.wait()
    caller.cancel()
    provider.release.set()
    with pytest.raises(asyncio.CancelledError):
        await caller

    after = await records.connection(connection.id)
    assert after is not None
    opened = credentials.open(after)
    assert opened is not None
    assert opened.access_token.get_secret_value() == "ghu_fictional_rotated"


@pytest.mark.asyncio
async def test_a_binding_checked_before_an_account_switch_is_not_stored_after_it(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = _credentials(records, clock)
    connection = await _connected(records, credentials, clock)
    switched = await credentials.reconnect(
        connection,
        AuthorizedAccount(UpstreamAccount("4712", "another-fictional-octo"), _tokens("other")),
        _HeldRefresh(),  # type: ignore[arg-type]
    )
    assert switched

    with pytest.raises(DmwError) as refused:
        await credentials.insert_binding(connection, _binding(connection, clock))
    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert await records.active_bindings_of(connection.id) == []


@pytest.mark.asyncio
async def test_a_failed_account_switch_keeps_what_was_bound(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = _credentials(records, clock)
    connection = await _connected(records, credentials, clock)
    binding = _binding(connection, clock)
    await credentials.insert_binding(connection, binding)
    refreshed = await records.replace_tokens(
        connection, credentials.seal(connection.id, _tokens("second")), now=clock.now()
    )
    assert refreshed is not None

    # Switching from the record as it was before that refresh fails, and changes nothing.
    switched = await credentials.reconnect(
        connection,
        AuthorizedAccount(UpstreamAccount("4712", "another-fictional-octo"), _tokens("other")),
        _HeldRefresh(),  # type: ignore[arg-type]
    )

    assert not switched
    assert [kept.id for kept in await records.active_bindings_of(connection.id)] == [binding.id]


async def _due(
    records: ExternalConnectionRecords, credentials: ConnectionCredentials, clock: ControlledClock
) -> StoredConnection:
    """A connection whose access token is due, so the next use refreshes it."""
    connection = await _connected(records, credentials, clock)
    due = TokenSet(
        SecretStr("ghu_fictional_due"), clock.now(), SecretStr("ghr_fictional_due"), None
    )
    written = await records.replace_tokens(
        connection, credentials.seal(connection.id, due), now=clock.now()
    )
    assert written is not None
    return written


@pytest.mark.asyncio
async def test_a_disconnect_after_a_refresh_withdraws_the_pair_the_refresh_wrote(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = _credentials(records, clock)
    stored = await _due(records, credentials, clock)
    provider = _HeldRefresh()

    refresh = asyncio.create_task(
        credentials.use(stored.connection.id, provider, _tokens_of)  # type: ignore[arg-type]
    )
    await provider.started.wait()
    disconnect = asyncio.create_task(credentials.disconnect(stored.connection.id, provider))  # type: ignore[arg-type]
    await asyncio.sleep(0.05)
    provider.release.set()
    await refresh

    assert await disconnect is RemoteRevocation.REVOKED
    assert provider.revoked == ["ghu_fictional_rotated"]
    after = await records.connection(stored.connection.id)
    assert after is not None
    assert after.tokens is None


@pytest.mark.asyncio
async def test_a_cancelled_disconnect_still_withdraws_and_records_the_answer(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = _credentials(records, clock)
    connection = await _connected(records, credentials, clock)
    provider = _HeldRefresh(revoke_release=asyncio.Event())

    caller = asyncio.create_task(credentials.disconnect(connection.id, provider))  # type: ignore[arg-type]
    await provider.revoke_started.wait()
    caller.cancel()
    assert provider.revoke_release is not None
    provider.revoke_release.set()
    with pytest.raises(asyncio.CancelledError):
        await caller

    after = await records.connection(connection.id)
    assert after is not None
    assert after.tokens is None
    assert after.connection.remote_revocation is RemoteRevocation.REVOKED
    assert await credentials.disconnect(connection.id, provider) is RemoteRevocation.REVOKED  # type: ignore[arg-type]
    assert provider.revoked == ["ghu_fictional_first"]


@pytest.mark.asyncio
async def test_a_disconnect_that_stopped_half_way_is_finished_when_asked_again(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    credentials = _credentials(records, clock)
    connection = await _connected(records, credentials, clock)
    # Revoked here, the provider not asked yet: the sealed tokens are still there.
    revoked = await records.change_state(
        connection, ExternalConnectionState.REVOKED, now=clock.now()
    )
    assert revoked is not None
    assert revoked.tokens is not None
    provider = _HeldRefresh()

    assert await credentials.disconnect(connection.id, provider) is RemoteRevocation.REVOKED  # type: ignore[arg-type]
    assert provider.revoked == ["ghu_fictional_first"]


@pytest.mark.asyncio
async def test_no_use_of_the_tokens_starts_once_a_disconnect_has_begun(
    records: ExternalConnectionRecords, clock: ControlledClock
) -> None:
    # A use that read the connection while it was active waits for the disconnect, then
    # finds it revoked: its work never runs, though the tokens are not due.
    credentials = _credentials(records, clock)
    connection = await _connected(records, credentials, clock)
    provider = _HeldRefresh(revoke_release=asyncio.Event())
    used: list[str] = []

    async def work(stored: StoredConnection, tokens: TokenSet) -> None:
        del stored
        used.append(tokens.access_token.get_secret_value())

    disconnect = asyncio.create_task(credentials.disconnect(connection.id, provider))  # type: ignore[arg-type]
    await provider.revoke_started.wait()
    use = asyncio.create_task(credentials.use(connection.id, provider, work))  # type: ignore[arg-type]
    await asyncio.sleep(0.05)
    assert provider.revoke_release is not None
    provider.revoke_release.set()
    await disconnect

    with pytest.raises(DmwError) as refused:
        await use
    assert refused.value.code is ErrorCode.PERMISSION_DENIED
    assert used == []
