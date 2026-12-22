"""Server keys' ports: the records of keys and server hosts, and what server hosts need of
module A, all filled in by the composition root (§4.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    import uuid
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId, ProjectId, UserId
    from dmw.threads.server_keys.budgets import Budget, Reservation, Settlement
    from dmw.threads.server_keys.model import ServerHostRecord, ServerKey


class ServerKeyRecords(Protocol):
    """Server keys: one active key per route, which the store itself keeps."""

    async def ensure_indexes(self) -> None: ...

    async def insert(self, key: ServerKey) -> bool:
        """True if written; false if its ID is taken, or its route has an active key."""
        ...

    async def find(self, key_id: uuid.UUID) -> ServerKey | None: ...

    async def active_by_route(self, route_id: str) -> ServerKey | None: ...

    async def list_all(self) -> list[ServerKey]:
        """Newest first."""
        ...

    async def change_budget(self, key: ServerKey, budget: Budget) -> ServerKey | None:
        """The new budget on the revision read, if the key is still active; `None` if it
        changed since."""
        ...

    async def revoke(self, key: ServerKey, now: datetime) -> bool:
        """Revoke and delete the ciphertext at once (PR-2), if the key is still in the state
        it was read in; false otherwise."""
        ...

    async def reserve(self, key: ServerKey, period: str, calls: int) -> Reservation:
        """Reserve `calls` within the key's budget, in one conditional update; a later period
        starts its counters first, and a period never moves back. Only on the revision read:
        `KEY_CHANGED` once the key changed or counts a later period than `period`, whatever
        its budget. Of two turns wanting the last calls, one gets them, the other
        `OVER_BUDGET`."""
        ...

    async def settle(
        self, key_id: uuid.UUID, *, reserved_calls: int, settlement: Settlement
    ) -> None:
        """Release a turn's reservation and count what it is charged."""
        ...


class ServerHostRecords(Protocol):
    """Server hosts: at most one per person, which the store itself keeps."""

    async def ensure_indexes(self) -> None: ...

    async def insert(self, host: ServerHostRecord) -> bool:
        """True if written; false if the person has a server host already."""
        ...

    async def of_connector(self, connector_id: uuid.UUID) -> ServerHostRecord | None: ...

    async def replace(self, host: ServerHostRecord, *, previous: uuid.UUID) -> bool:
        """Put `host` in place of the person's host on connector `previous`; false if that
        is no longer theirs."""
        ...

    async def list_all(self) -> list[ServerHostRecord]:
        """Oldest first."""
        ...


class ServerKeyUsers(Protocol):
    """Who may run agent turns on the server's keys: module A's answer from the projects'
    rule `server_key_groups` (MA-C4)."""

    async def may_use(self, user_id: UserId, project_id: ProjectId) -> bool: ...

    async def everyone(self) -> frozenset[UserId]:
        """Everyone who may use the keys in at least one project: who gets a server host."""
        ...


class ServerHostAccounts(Protocol):
    async def pair_server_host(
        self, user_id: UserId, *, public_key: str, label: str, version: str
    ) -> ConnectorId:
        """Pair a connector device for `user_id` with this Ed25519 public key (base64url),
        as if the user had approved its pairing. Raises `DmwError` as pairing does."""
        ...

    async def host_device_active(self, user_id: UserId, connector_id: ConnectorId) -> bool:
        """Whether the person's server host device is still paired: a password change, a
        reset or a revoke ends it like any of their connectors."""
        ...

    def authentication_message(self, connector_id: ConnectorId, nonce: str) -> bytes:
        """The bytes a connector signs to answer the hub's challenge (ADR-0009)."""
        ...
