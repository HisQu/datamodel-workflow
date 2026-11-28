"""App records of external connections, over the kernel's `DocumentCollection` port.

- `accounts_external_connections`: one per person and provider instance; tokens only
  sealed by the server's vault, never in plain text. A token change is a compare-and-swap
  on `revision`, so two refreshes cannot both win and a revocation is never undone.
- `accounts_external_bindings`: which project's source reads which repository through
  which connection, and who consented when.
- `accounts_external_connect_attempts`: a started "Connect", keyed by the SHA-256 of its
  one-time `state`, consumed once; the database removes stale ones.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Final

from pydantic import Field

from dmw.accounts.external_connections.model import (
    BindingState,
    ConnectAttempt,
    ConnectionOwnerKind,
    ExternalConnection,
    ExternalConnectionId,
    ExternalConnectionState,
    RemoteRevocation,
    RepositoryBinding,
    RepositoryBindingId,
    RepositoryLocator,
    SealedTokens,
    StoredConnection,
    UpstreamAccount,
)
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.persistence.documents import IndexDefinition, InsertOutcome, SortDirection
from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.secret_vault.stored import StoredSealed

if TYPE_CHECKING:
    from dmw.kernel.persistence.documents import Document, DocumentCollection

EXTERNAL_CONNECTIONS_COLLECTION_NAME: Final = "accounts_external_connections"
EXTERNAL_BINDINGS_COLLECTION_NAME: Final = "accounts_external_bindings"
EXTERNAL_CONNECT_ATTEMPTS_COLLECTION_NAME: Final = "accounts_external_connect_attempts"

EXTERNAL_CONNECTION_INDEXES: Final = (
    IndexDefinition(
        name="one_per_owner_and_provider",
        keys=(
            ("provider_instance", SortDirection.ASCENDING),
            ("owner_kind", SortDirection.ASCENDING),
            ("owner_user_id", SortDirection.ASCENDING),
        ),
        unique=True,
    ),
)
EXTERNAL_BINDING_INDEXES: Final = (
    IndexDefinition(name="connection", keys=(("connection_id", SortDirection.ASCENDING),)),
)
EXTERNAL_CONNECT_ATTEMPT_INDEXES: Final = (
    IndexDefinition(
        name="expiry", keys=(("expires_at", SortDirection.ASCENDING),), expire_after_seconds=0
    ),
)


class _TokensDocument(StoredDocument):
    access_token: StoredSealed
    access_expires_at: datetime | None
    refresh_token: StoredSealed | None
    refresh_expires_at: datetime | None


class _ConnectionDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    provider_kind: str
    provider_instance: str
    owner_kind: ConnectionOwnerKind
    owner_user_id: uuid.UUID
    upstream_account_id: str
    upstream_login: str
    state: ExternalConnectionState
    tokens: _TokensDocument | None
    revision: int
    generation: int
    connected_at: datetime
    updated_at: datetime
    remote_revocation: RemoteRevocation | None


class _BindingDocument(StoredDocument):
    id: uuid.UUID = Field(alias="_id")
    connection_id: uuid.UUID
    project_id: uuid.UUID
    repository_host_url: str
    repository_owner: str
    repository_name: str
    repository_id: str
    consented_by: uuid.UUID
    consented_at: datetime
    state: BindingState
    revoked_at: datetime | None


class _AttemptDocument(StoredDocument):
    id: str = Field(alias="_id")
    actor: uuid.UUID
    provider_kind: str
    code_verifier: StoredSealed
    return_to: str
    expires_at: datetime
    consumed: bool


def _tokens_document(tokens: SealedTokens) -> _TokensDocument:
    return _TokensDocument(
        access_token=StoredSealed.of(tokens.access_token),
        access_expires_at=tokens.access_expires_at,
        refresh_token=None
        if tokens.refresh_token is None
        else StoredSealed.of(tokens.refresh_token),
        refresh_expires_at=tokens.refresh_expires_at,
    )


def _connection_from(document: Document) -> StoredConnection:
    stored = _ConnectionDocument.from_document(document)
    tokens = stored.tokens
    return StoredConnection(
        ExternalConnection(
            id=ExternalConnectionId(stored.id),
            provider_kind=stored.provider_kind,
            provider_instance=stored.provider_instance,
            owner_kind=stored.owner_kind,
            owner_user_id=UserId(stored.owner_user_id),
            account=UpstreamAccount(stored.upstream_account_id, stored.upstream_login),
            state=stored.state,
            revision=stored.revision,
            generation=stored.generation,
            connected_at=stored.connected_at,
            access_expires_at=None if tokens is None else tokens.access_expires_at,
            refresh_expires_at=None if tokens is None else tokens.refresh_expires_at,
            remote_revocation=stored.remote_revocation,
        ),
        None
        if tokens is None
        else SealedTokens(
            access_token=tokens.access_token.sealed(),
            access_expires_at=tokens.access_expires_at,
            refresh_token=None if tokens.refresh_token is None else tokens.refresh_token.sealed(),
            refresh_expires_at=tokens.refresh_expires_at,
        ),
    )


def _binding_from(document: Document) -> RepositoryBinding:
    stored = _BindingDocument.from_document(document)
    return RepositoryBinding(
        id=RepositoryBindingId(stored.id),
        connection_id=ExternalConnectionId(stored.connection_id),
        project_id=ProjectId(stored.project_id),
        repository=RepositoryLocator(
            stored.repository_host_url, stored.repository_owner, stored.repository_name
        ),
        repository_id=stored.repository_id,
        consented_by=UserId(stored.consented_by),
        consented_at=stored.consented_at,
        state=stored.state,
    )


class MongoExternalConnectionRecords:
    __slots__ = ("_attempts", "_bindings", "_connections")

    def __init__(
        self,
        connections: DocumentCollection,
        bindings: DocumentCollection,
        attempts: DocumentCollection,
    ) -> None:
        self._connections = connections
        self._bindings = bindings
        self._attempts = attempts

    # ------------------------------------------------------------ connections

    async def connection(self, connection_id: ExternalConnectionId) -> StoredConnection | None:
        document = await self._connections.find_one({"_id": connection_id.value})
        return None if document is None else _connection_from(document)

    async def connection_of(self, provider_instance: str, owner: UserId) -> StoredConnection | None:
        document = await self._connections.find_one(
            {
                "provider_instance": provider_instance,
                "owner_kind": ConnectionOwnerKind.PERSON.value,
                "owner_user_id": owner.value,
            }
        )
        return None if document is None else _connection_from(document)

    async def insert_connection(
        self, connection: ExternalConnection, tokens: SealedTokens, *, now: datetime
    ) -> bool:
        """False if this person already has a connection to the provider instance."""
        document = _ConnectionDocument(
            id=connection.id.value,
            provider_kind=connection.provider_kind,
            provider_instance=connection.provider_instance,
            owner_kind=connection.owner_kind,
            owner_user_id=connection.owner_user_id.value,
            upstream_account_id=connection.account.account_id,
            upstream_login=connection.account.login,
            state=connection.state,
            tokens=_tokens_document(tokens),
            revision=connection.revision,
            generation=connection.generation,
            connected_at=connection.connected_at,
            updated_at=now,
            remote_revocation=None,
        )
        return await self._connections.insert_one(document.to_document()) is InsertOutcome.INSERTED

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
        return await self._swap(
            connection,
            {
                "upstream_account_id": account.account_id,
                "upstream_login": account.login,
                "state": state.value,
                "tokens": _tokens_document(tokens).to_document(),
                "connected_at": now,
                "remote_revocation": None,
            },
            now=now,
            revoke=account.account_id != connection.account.account_id,
        )

    async def replace_tokens(
        self, connection: ExternalConnection, tokens: SealedTokens, *, now: datetime
    ) -> StoredConnection | None:
        """A refreshed pair, written only on the revision it was refreshed from."""
        return await self._swap(
            connection, {"tokens": _tokens_document(tokens).to_document()}, now=now
        )

    async def change_state(
        self, connection: ExternalConnection, state: ExternalConnectionState, *, now: datetime
    ) -> StoredConnection | None:
        """A revocation raises the generation and keeps the sealed tokens: they are needed to
        withdraw the grant at the provider, then deleted (`finish_revocation`)."""
        changes: Document = {"state": state.value}
        return await self._swap(
            connection, changes, now=now, revoke=state is ExternalConnectionState.REVOKED
        )

    async def finish_revocation(
        self, connection_id: ExternalConnectionId, outcome: RemoteRevocation, *, now: datetime
    ) -> None:
        """The provider's answer to a revocation; the tokens are deleted with it."""
        await self._connections.update_one(
            {"_id": connection_id.value, "state": ExternalConnectionState.REVOKED.value},
            {
                "$set": {"tokens": None, "remote_revocation": outcome.value, "updated_at": now},
                "$inc": {"revision": 1},
            },
        )

    async def _swap(
        self,
        connection: ExternalConnection,
        changes: Document,
        *,
        now: datetime,
        revoke: bool = False,
    ) -> StoredConnection | None:
        """`revoke` raises the generation as well as the revision."""
        increments = {"revision": 1, "generation": 1} if revoke else {"revision": 1}
        document = await self._connections.find_one_and_update(
            {"_id": connection.id.value, "revision": connection.revision},
            {"$set": {**changes, "updated_at": now}, "$inc": increments},
        )
        return None if document is None else _connection_from(document)

    # ------------------------------------------------------------ bindings

    async def insert_binding(self, binding: RepositoryBinding) -> None:
        document = _BindingDocument(
            id=binding.id.value,
            connection_id=binding.connection_id.value,
            project_id=binding.project_id.value,
            repository_host_url=binding.repository.host_url,
            repository_owner=binding.repository.owner,
            repository_name=binding.repository.name,
            repository_id=binding.repository_id,
            consented_by=binding.consented_by.value,
            consented_at=binding.consented_at,
            state=binding.state,
            revoked_at=None,
        )
        await self._bindings.insert_one(document.to_document())

    async def binding(self, binding_id: RepositoryBindingId) -> RepositoryBinding | None:
        document = await self._bindings.find_one({"_id": binding_id.value})
        return None if document is None else _binding_from(document)

    async def active_bindings_of(
        self, connection_id: ExternalConnectionId
    ) -> list[RepositoryBinding]:
        documents = await self._bindings.find_many(
            {"connection_id": connection_id.value, "state": BindingState.ACTIVE.value},
            sort=(("consented_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_binding_from(document) for document in documents]

    async def active_bindings_in(self, project_id: ProjectId) -> list[RepositoryBinding]:
        documents = await self._bindings.find_many(
            {"project_id": project_id.value, "state": BindingState.ACTIVE.value},
            sort=(("consented_at", SortDirection.ASCENDING),),
            limit=None,
        )
        return [_binding_from(document) for document in documents]

    async def revoke_bindings(
        self, binding_ids: list[RepositoryBindingId], *, now: datetime
    ) -> None:
        await self._bindings.update_many(
            {
                "_id": {"$in": [binding_id.value for binding_id in binding_ids]},
                "state": BindingState.ACTIVE.value,
            },
            {"$set": {"state": BindingState.REVOKED.value, "revoked_at": now}},
        )

    async def delete_bindings_in(self, project_id: ProjectId) -> int:
        return await self._bindings.delete_many({"project_id": project_id.value})

    # ------------------------------------------------------------ connect attempts

    async def insert_attempt(self, attempt: ConnectAttempt) -> None:
        document = _AttemptDocument(
            id=attempt.digest,
            actor=attempt.actor.value,
            provider_kind=attempt.provider_kind,
            code_verifier=StoredSealed.of(attempt.code_verifier),
            return_to=attempt.return_to,
            expires_at=attempt.expires_at,
            consumed=False,
        )
        await self._attempts.insert_one(document.to_document())

    async def consume_attempt(self, digest: str) -> ConnectAttempt | None:
        """The attempt, once: a second call with the same `state` gets `None`."""
        document = await self._attempts.find_one_and_update(
            {"_id": digest, "consumed": False}, {"$set": {"consumed": True}}
        )
        if document is None:
            return None
        stored = _AttemptDocument.from_document(document)
        return ConnectAttempt(
            digest=stored.id,
            actor=UserId(stored.actor),
            provider_kind=stored.provider_kind,
            code_verifier=stored.code_verifier.sealed(),
            return_to=stored.return_to,
            expires_at=stored.expires_at,
        )
