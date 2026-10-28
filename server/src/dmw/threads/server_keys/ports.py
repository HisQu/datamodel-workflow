"""Server keys' ports: the records of keys and grants, and what server hosts need of module
A, both filled in by the composition root (§4.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    import uuid
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId, UserId
    from dmw.threads.server_keys.grants import Budget, GrantEvent, Reservation, Settlement
    from dmw.threads.server_keys.model import ServerKey, ServerKeyGrant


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

    async def change_flags(
        self, key: ServerKey, *, trial_allowed: bool, host_pays_allowed: bool
    ) -> bool:
        """False if the key is not active now."""
        ...

    async def revoke(self, key: ServerKey, now: datetime) -> bool:
        """Revoke and delete the ciphertext at once (PR-2), if the key is still in the state
        it was read in; false otherwise."""
        ...


class GrantRecords(Protocol):
    """Grants of server keys: one open grant per user, which the store itself keeps."""

    async def ensure_indexes(self) -> None: ...

    async def insert(self, grant: ServerKeyGrant) -> bool:
        """True if written; false if its ID is taken, or the user has an open grant."""
        ...

    async def find(self, grant_id: uuid.UUID) -> ServerKeyGrant | None: ...

    async def open_of_user(self, user_id: uuid.UUID) -> ServerKeyGrant | None:
        """The user's grant that is not revoked, if any."""
        ...

    async def open_pool(self) -> ServerKeyGrant | None: ...

    async def of_connector(self, connector_id: uuid.UUID) -> ServerKeyGrant | None: ...

    async def list_all(self) -> list[ServerKeyGrant]:
        """Newest first."""
        ...

    async def list_open(self) -> list[ServerKeyGrant]:
        """Grants not revoked, oldest first."""
        ...

    async def transition(
        self, grant: ServerKeyGrant, event: GrantEvent, now: datetime
    ) -> ServerKeyGrant | None:
        """Move along the grant machine on the revision read; `None` if it changed since."""
        ...

    async def change_terms(
        self,
        grant: ServerKeyGrant,
        *,
        routes: list[str] | None,
        budget: Budget,
        expires_at: datetime | None,
        now: datetime,
    ) -> ServerKeyGrant | None:
        """New terms on the revision read; `None` if it changed since."""
        ...

    async def reserve(self, grant: ServerKeyGrant, period: str, calls: int) -> Reservation:
        """Reserve `calls` within the budget, in one conditional update; a later period
        starts its counters first, and a period never moves back. Only on the revision read,
        whose terms the caller checked: `GRANT_CHANGED` once the grant changed or counts a
        later period than `period`, whatever its budget. Of two turns wanting the last
        calls, one gets them, the other `OVER_BUDGET`."""
        ...

    async def settle(
        self, grant_id: uuid.UUID, *, reserved_calls: int, settlement: Settlement
    ) -> None:
        """Release a turn's reservation and count what it is charged."""
        ...


class ServerHostAccounts(Protocol):
    async def pair_server_host(
        self, user_id: UserId, *, public_key: str, label: str, version: str
    ) -> ConnectorId:
        """Pair a connector device for `user_id` with this Ed25519 public key (base64url),
        as if the user had approved its pairing. Raises `DmwError` as pairing does."""
        ...

    async def revoke_server_host(self, connector_id: ConnectorId, *, revoked_by: UserId) -> None:
        """Revoke the server host's connector for the account administrator `revoked_by`;
        the hub then closes its connection."""
        ...

    def authentication_message(self, connector_id: ConnectorId, nonce: str) -> bytes:
        """The bytes a connector signs to answer the hub's challenge (ADR-0009)."""
        ...
