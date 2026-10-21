"""What server hosts need of module A, filled in by the composition root (§4.3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from dmw.kernel.ids import ConnectorId, UserId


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
