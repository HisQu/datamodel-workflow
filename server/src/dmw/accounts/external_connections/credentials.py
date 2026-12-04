"""`ConnectionCredentials`: the one place a connection's tokens are sealed, opened,
refreshed and dropped (ADR-0035 D7, D8).

Every change of a connection and its bindings runs under the connection's one lock, to its
end even if cancelled: a refresh, a revocation, an account switch, a new binding, and a
mirror's last check before it publishes. Writes compare-and-swap on the revision too, so
a refusal, the one write outside the lock, never undoes them, nor they it.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final, final

from pydantic import SecretStr

from dmw.accounts.external_connections.model import (
    CONNECTION_STATE_MACHINE,
    ExternalConnectionEvent,
    ExternalConnectionState,
    RemoteRevocation,
    SealedTokens,
    TokenSet,
)
from dmw.accounts.external_connections.provider_port import GrantRefusedError
from dmw.kernel.background_tasks import finish_despite_cancellation
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from dmw.accounts.external_connections.model import (
        AuthorizedAccount,
        ExternalConnection,
        ExternalConnectionId,
        RepositoryBinding,
        RepositoryFacts,
        RepositoryLocator,
        StoredConnection,
    )
    from dmw.accounts.external_connections.provider_port import ExternalProvider
    from dmw.accounts.persistence.ports.external_connections import ExternalConnectionRecords
    from dmw.accounts.ports import Clock
    from dmw.kernel.secret_vault import KeyVault

REFRESH_MARGIN: Final = timedelta(minutes=1)
"""A user token this close to its expiry is refreshed before use."""
_SWAP_ATTEMPTS: Final = 3
_DISPLAY_NAMES: Final = {"github": "GitHub"}
REPOSITORY_NOT_GRANTED: Final = "repository_not_granted"


def provider_display_name(kind: str) -> str:
    return _DISPLAY_NAMES.get(kind, kind)


def repository_not_granted(provider: str, repository: str) -> DmwError:
    """The one denial of an import from a repository DMW may not read (#227): private, and
    not both seen through the person's connection and covered by an installation of DMW's
    App (ADR-0035 D5), or missing. It names what a private repository needs without saying
    which part is missing, which DMW cannot always tell. Every import form gets it, whichever
    check finds it; the web app words its `reason` with the remedy."""
    name = provider_display_name(provider)
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        f"DMW cannot read {repository}. A private repository needs your {name} connection,"
        " made on your account page, and DMW's App installed on it by whoever manages its"
        " account or organisation. Or check the address.",
        details={"provider": provider, "name": repository, "reason": REPOSITORY_NOT_GRANTED},
    )


def access_refused(provider: str, rule: str) -> DmwError:
    """Why a connection gives no access now; `rule` is a stable code, never a token."""
    return DmwError(
        ErrorCode.PERMISSION_DENIED,
        "This external connection gives no access now; its owner may need to connect again.",
        details={"provider": provider, "rule": rule},
    )


def _associated_data(connection_id: ExternalConnectionId, kind: str) -> str:
    return f"dmw-external-connection/1|{connection_id}|{kind}"


@final
class ConnectionCredentials:
    __slots__ = ("_clock", "_locks", "_records", "_vault")

    def __init__(
        self, *, records: ExternalConnectionRecords, vault: KeyVault, clock: Clock
    ) -> None:
        self._records = records
        self._vault = vault
        self._clock = clock
        self._locks: dict[ExternalConnectionId, asyncio.Lock] = {}

    @property
    def vault(self) -> KeyVault:
        return self._vault

    def seal(self, connection_id: ExternalConnectionId, tokens: TokenSet) -> SealedTokens:
        return SealedTokens(
            access_token=self._vault.seal(
                tokens.access_token.get_secret_value(),
                _associated_data(connection_id, "access"),
            ),
            access_expires_at=tokens.access_expires_at,
            refresh_token=None
            if tokens.refresh_token is None
            else self._vault.seal(
                tokens.refresh_token.get_secret_value(),
                _associated_data(connection_id, "refresh"),
            ),
            refresh_expires_at=tokens.refresh_expires_at,
        )

    def open(self, stored: StoredConnection) -> TokenSet | None:
        """The tokens, sealed or not; `None` once a revocation's answer is recorded. A revoked
        connection keeps them only until then, and `use` refuses them meanwhile."""
        if stored.tokens is None:
            return None
        connection_id = stored.connection.id
        refresh = stored.tokens.refresh_token
        return TokenSet(
            access_token=SecretStr(
                self._vault.open(
                    stored.tokens.access_token, _associated_data(connection_id, "access")
                )
            ),
            access_expires_at=stored.tokens.access_expires_at,
            refresh_token=None
            if refresh is None
            else SecretStr(self._vault.open(refresh, _associated_data(connection_id, "refresh"))),
            refresh_expires_at=stored.tokens.refresh_expires_at,
        )

    def lock(self, connection_id: ExternalConnectionId) -> asyncio.Lock:
        """The one lock of a connection: held to use or refresh its tokens, revoke it, switch
        its upstream account, bind a repository through it, and while a mirror checks its
        lease one last time and publishes. What runs under it runs to its end even if
        cancelled."""
        return self._locks.setdefault(connection_id, asyncio.Lock())

    async def use[ResultT](
        self,
        connection_id: ExternalConnectionId,
        provider: ExternalProvider,
        work: Callable[[StoredConnection, TokenSet], Awaitable[ResultT]],
    ) -> ResultT:
        """The only way a connection's tokens are used (ADR-0035 D8): `work` runs with the
        current tokens as one operation under the connection's lock, to its end even if
        cancelled. The connection is read again and must be active, its tokens are refreshed
        first when due (a provider rotates the pair, so the new one must be stored), and no
        revocation, account switch or other refresh lands while `work` uses them."""
        async with self.lock(connection_id):
            return await finish_despite_cancellation(self._used(connection_id, provider, work))

    async def inspect(
        self,
        stored: StoredConnection,
        provider: ExternalProvider,
        repository: RepositoryLocator,
        tokens: TokenSet,
    ) -> RepositoryFacts | None:
        """The repository as the person sees it. A token the provider no longer accepts
        (the person withdrew DMW's App there) moves the connection to `needs_reconnect`."""
        try:
            return await provider.inspect(repository, tokens.access_token)
        except GrantRefusedError:
            await self.refuse(stored.connection)
            raise access_refused(provider.kind, "needs_reconnect") from None

    async def refuse(self, connection: ExternalConnection) -> None:
        """The provider refused the tokens of `connection` as read: `needs_reconnect`, but
        only if nothing changed since. A refusal of an older pair never touches a newer
        one a refresh or a reconnect wrote meanwhile (no retry)."""
        if connection.state is not ExternalConnectionState.ACTIVE:
            return
        target = CONNECTION_STATE_MACHINE.apply(
            connection.state, ExternalConnectionEvent.REFRESH_REFUSED
        )
        await self._records.change_state(connection, target, now=self._clock.now())

    async def reconnect(
        self,
        connection: ExternalConnection,
        authorized: AuthorizedAccount,
        provider: ExternalProvider,
    ) -> bool:
        """New tokens on `connection` as read; `False` if it changed meanwhile, and then
        nothing changed. Another upstream account raises the generation and stops what was
        bound through the old one, only once the new account is written."""

        async def switched() -> bool:
            written = await self._records.reconnect(
                connection,
                account=authorized.account,
                state=CONNECTION_STATE_MACHINE.apply(
                    connection.state, ExternalConnectionEvent.RECONNECT
                ),
                tokens=self.seal(connection.id, authorized.tokens),
                now=self._clock.now(),
            )
            if written is None:
                return False
            if written.connection.generation != connection.generation:
                await self.stop_bindings(
                    await self._records.active_bindings_of(connection.id), provider
                )
            return True

        async with self.lock(connection.id):
            return await finish_despite_cancellation(switched())

    async def insert_binding(self, seen: ExternalConnection, binding: RepositoryBinding) -> None:
        """Store `binding`, made after checking `seen`, only if the connection is still that
        one: active, the same upstream account, no revocation or account switch since."""

        async def inserted() -> None:
            current = await self._records.connection(seen.id)
            if (
                current is None
                or current.connection.state is not ExternalConnectionState.ACTIVE
                or current.connection.generation != seen.generation
                or current.connection.account.account_id != seen.account.account_id
            ):
                raise access_refused(seen.provider_kind, "changed")
            await self._records.insert_binding(binding)

        async with self.lock(seen.id):
            await finish_despite_cancellation(inserted())

    async def disconnect(
        self, connection_id: ExternalConnectionId, provider: ExternalProvider | None
    ) -> RemoteRevocation:
        """Stop the connection here, then withdraw it at the provider, as one operation under
        the connection's lock that runs to its end: no refresh can rotate the pair between
        the stop and the withdrawal, and a cancellation cannot leave the withdrawal undone.
        The connection is revoked first (every use is refused from then on); its sealed
        tokens stay until the provider has answered, so a disconnect that stopped half-way,
        asked again, finishes the withdrawal. A missing answer is never reported as done."""
        async with self.lock(connection_id):
            return await finish_despite_cancellation(self._disconnected(connection_id, provider))

    async def stop_bindings(
        self, bindings: list[RepositoryBinding], provider: ExternalProvider | None
    ) -> None:
        """Revoke `bindings`; the caller holds the connection's lock where it has one."""
        if not bindings:
            return
        await self._records.revoke_bindings(
            [binding.id for binding in bindings], now=self._clock.now()
        )
        if provider is not None:
            await provider.release_access(frozenset(binding.repository_id for binding in bindings))

    async def _used[ResultT](
        self,
        connection_id: ExternalConnectionId,
        provider: ExternalProvider,
        work: Callable[[StoredConnection, TokenSet], Awaitable[ResultT]],
    ) -> ResultT:
        current = await self._records.connection(connection_id)
        if current is None:
            raise access_refused(provider.kind, "connection")
        tokens = self._usable(current, provider)
        if tokens.access_due(self._clock.now(), REFRESH_MARGIN):
            current, tokens = await self._refreshed(current, tokens, provider)
        return await work(current, tokens)

    async def _refreshed(
        self, current: StoredConnection, tokens: TokenSet, provider: ExternalProvider
    ) -> tuple[StoredConnection, TokenSet]:
        if not provider.capabilities.refresh:
            raise access_refused(provider.kind, "expired")
        try:
            refreshed = await provider.refresh(tokens)
        except GrantRefusedError:
            await self.refuse(current.connection)
            raise access_refused(provider.kind, "needs_reconnect") from None
        written = await self._records.replace_tokens(
            current.connection,
            self.seal(current.connection.id, refreshed),
            now=self._clock.now(),
        )
        if written is None:
            # Changed by a refusal meanwhile (the only write outside the lock).
            raise access_refused(provider.kind, "changed")
        return written, refreshed

    async def _disconnected(
        self, connection_id: ExternalConnectionId, provider: ExternalProvider | None
    ) -> RemoteRevocation:
        stored = await self._records.connection(connection_id)
        for _ in range(_SWAP_ATTEMPTS):
            if stored is None or stored.connection.state is ExternalConnectionState.REVOKED:
                break
            target = CONNECTION_STATE_MACHINE.apply(
                stored.connection.state, ExternalConnectionEvent.REVOKE
            )
            written = await self._records.change_state(
                stored.connection, target, now=self._clock.now()
            )
            # `None`: a refusal, the one write outside the lock, came first; read again.
            stored = written or await self._records.connection(connection_id)
        if stored is None or stored.connection.state is not ExternalConnectionState.REVOKED:
            raise DmwError(ErrorCode.INTERNAL_ERROR, "An external connection kept changing.")
        await self.stop_bindings(await self._records.active_bindings_of(connection_id), provider)
        tokens = self.open(stored)
        if tokens is None:
            # Withdrawn before; its answer, or "failed" if none was recorded.
            return stored.connection.remote_revocation or RemoteRevocation.FAILED
        outcome = (
            await provider.revoke(tokens)
            if provider is not None and provider.capabilities.revoke
            else RemoteRevocation.UNSUPPORTED
        )
        await self._records.finish_revocation(connection_id, outcome, now=self._clock.now())
        return outcome

    def _usable(self, stored: StoredConnection, provider: ExternalProvider) -> TokenSet:
        if stored.connection.state is ExternalConnectionState.NEEDS_RECONNECT:
            raise access_refused(provider.kind, "needs_reconnect")
        tokens = self.open(stored)
        if stored.connection.state is not ExternalConnectionState.ACTIVE or tokens is None:
            raise access_refused(provider.kind, "revoked")
        return tokens
