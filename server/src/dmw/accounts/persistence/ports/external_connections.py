"""Record port of external connections (ADR-0035): one connection per person and provider
instance with its sealed tokens, the repository bindings it serves, and started "Connect"
attempts. A token change is a compare-and-swap on the connection's revision, so two
refreshes cannot both win and a revocation is never undone."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.external_connections.model import (
        ConnectAttempt,
        ExternalConnection,
        ExternalConnectionId,
        ExternalConnectionState,
        RemoteRevocation,
        RepositoryBinding,
        RepositoryBindingId,
        SealedTokens,
        StoredConnection,
        UpstreamAccount,
    )
    from dmw.kernel.ids import ProjectId, UserId


class ExternalConnectionRecords(Protocol):
    async def connection(self, connection_id: ExternalConnectionId) -> StoredConnection | None: ...

    async def connection_of(
        self, provider_instance: str, owner: UserId
    ) -> StoredConnection | None: ...

    async def insert_connection(
        self, connection: ExternalConnection, tokens: SealedTokens, *, now: datetime
    ) -> bool:
        """False if this person already has a connection to the provider instance."""
        ...

    async def reconnect(
        self,
        connection: ExternalConnection,
        *,
        account: UpstreamAccount,
        state: ExternalConnectionState,
        tokens: SealedTokens,
        now: datetime,
    ) -> StoredConnection | None:
        """New tokens and account on the record as last read; `None` if it changed since.
        Another upstream account raises the generation, so no older lease holds."""
        ...

    async def replace_tokens(
        self, connection: ExternalConnection, tokens: SealedTokens, *, now: datetime
    ) -> StoredConnection | None:
        """A refreshed pair, written only on the revision it was refreshed from."""
        ...

    async def change_state(
        self, connection: ExternalConnection, state: ExternalConnectionState, *, now: datetime
    ) -> StoredConnection | None:
        """On the revision last read; `None` if it changed since. A revocation raises the
        generation and keeps the sealed tokens: they are needed to withdraw the grant at the
        provider, then deleted (`finish_revocation`)."""
        ...

    async def finish_revocation(
        self, connection_id: ExternalConnectionId, outcome: RemoteRevocation, *, now: datetime
    ) -> None:
        """The provider's answer to a revocation; the tokens are deleted with it."""
        ...

    async def insert_binding(self, binding: RepositoryBinding) -> None: ...

    async def binding(self, binding_id: RepositoryBindingId) -> RepositoryBinding | None: ...

    async def active_bindings_of(
        self, connection_id: ExternalConnectionId
    ) -> list[RepositoryBinding]:
        """Oldest consent first."""
        ...

    async def active_bindings_in(self, project_id: ProjectId) -> list[RepositoryBinding]:
        """Oldest consent first."""
        ...

    async def revoke_bindings(
        self, binding_ids: list[RepositoryBindingId], *, now: datetime
    ) -> None: ...

    async def delete_bindings_in(self, project_id: ProjectId) -> int:
        """The project's repository bindings, at its purge (F121)."""
        ...

    async def insert_attempt(self, attempt: ConnectAttempt) -> None: ...

    async def consume_attempt(self, digest: str) -> ConnectAttempt | None:
        """The attempt, once: a second call with the same `state` gets `None`. The store
        removes expired attempts later; the caller checks the expiry itself."""
        ...
