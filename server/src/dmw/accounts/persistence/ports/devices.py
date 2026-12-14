"""Record ports of paired devices and linked apps: device authorizations, connector
devices, companion links and their pending engine revocations."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from dmw.accounts.domain.companion_links import (
        CompanionActorAlias,
        CompanionActorLink,
        CompanionAppId,
    )
    from dmw.accounts.domain.connectors import (
        ConnectorDevice,
        DeviceAuthorization,
        DeviceAuthorizationState,
        PairingTicket,
        SwitchedOffTool,
        ToolApprovalMode,
    )
    from dmw.accounts.domain.credentials import TokenDigest
    from dmw.accounts.domain.identifiers import DeviceAuthorizationId, PairingTicketId
    from dmw.kernel.ids import ConnectorId, UserId


class DeviceAuthorizationRecords(Protocol):
    async def insert(
        self,
        authorization: DeviceAuthorization,
        *,
        device_code_digest: TokenDigest,
        user_code_digest: TokenDigest,
    ) -> bool:
        """True if written; false if the user code is taken, and the caller draws another."""
        ...

    async def find_by_device_code(self, digest: TokenDigest) -> DeviceAuthorization | None: ...

    async def find_by_user_code(self, digest: TokenDigest) -> DeviceAuthorization | None: ...

    async def find_by_id(
        self, authorization_id: DeviceAuthorizationId
    ) -> DeviceAuthorization | None: ...

    async def record_poll(self, authorization_id: DeviceAuthorizationId, now: datetime) -> None: ...

    async def decide(
        self,
        authorization_id: DeviceAuthorizationId,
        *,
        target: DeviceAuthorizationState,
        decided_by: UserId,
        now: datetime,
        connector_id: ConnectorId | None,
    ) -> bool:
        """Store an approval or denial, conditional on the authorization being pending and
        unexpired. Of concurrent decisions, at most one succeeds."""
        ...


class PairingTicketRecords(Protocol):
    async def replace_pending(
        self, ticket: PairingTicket, ticket_digest: TokenDigest, *, now: datetime
    ) -> None:
        """Store the account's new pending ticket and end its older ones; at most one stays
        pending, also when two are made at once."""
        ...

    async def find_by_digest(self, ticket_digest: TokenDigest) -> PairingTicket | None: ...

    async def find_by_id(self, ticket_id: PairingTicketId) -> PairingTicket | None: ...

    async def use(
        self, ticket_id: PairingTicketId, *, connector_id: ConnectorId, now: datetime
    ) -> bool:
        """Mark the ticket used for the connector it pairs, conditional on it being pending
        and unexpired. Of concurrent uses, at most one succeeds."""
        ...


class ConnectorDeviceRecords(Protocol):
    async def insert(self, connector: ConnectorDevice) -> bool:
        """True if written; false if a device with this ID exists already."""
        ...

    async def find_by_id(self, connector_id: ConnectorId) -> ConnectorDevice | None: ...

    async def list_of_user(self, user_id: UserId) -> list[ConnectorDevice]:
        """The user's devices, newest pairing first."""
        ...

    async def count_active_of_user(self, user_id: UserId) -> int: ...

    async def rename(self, connector_id: ConnectorId, given_name: str | None) -> bool:
        """Set or clear the name its owner gave an active device; False if it is not active now."""
        ...

    async def set_tool_approval(self, connector_id: ConnectorId, mode: ToolApprovalMode) -> bool:
        """Set an active device's tool approval setting; False if it is not active now."""
        ...

    async def set_switched_off_tools(
        self, connector_id: ConnectorId, tools: Sequence[SwitchedOffTool]
    ) -> bool:
        """Set the tools switched off on an active device; False if it is not active now."""
        ...

    async def revoke(self, connector_id: ConnectorId, *, revoked_by: UserId, now: datetime) -> bool:
        """Revoke an active device; False if it is not active now."""
        ...


class CompanionLinkRecords(Protocol):
    async def insert(self, link: CompanionActorLink) -> bool:
        """False when a live link of this account, or this subject, exists already."""
        ...

    async def find_live(
        self, app_id: CompanionAppId, user_id: UserId
    ) -> CompanionActorLink | None: ...

    async def list_of_user(self, user_id: UserId) -> list[CompanionActorLink]:
        """Every link of the account in any app, live or tombstoned."""
        ...

    async def find_by_subject(
        self, app_id: CompanionAppId, *, issuer: str, subject: str
    ) -> CompanionActorLink | None:
        """The link the exact issuer and subject are bound to, live or tombstoned."""
        ...

    async def find_by_actor_key(
        self, app_id: CompanionAppId, actor_key: str
    ) -> CompanionActorLink | None:
        """The link whose subject or recorded alias is `actor_key`, live or tombstoned."""
        ...

    async def tombstone(
        self, link: CompanionActorLink, *, by: UserId, reason: str, now: datetime
    ) -> CompanionActorLink | None:
        """Tombstone a live link; None if it was tombstoned meanwhile."""
        ...

    async def add_alias(
        self, link: CompanionActorLink, alias: CompanionActorAlias
    ) -> CompanionActorLink: ...


class CompanionRevocationRecords(Protocol):
    """Engine revocations that are due. A record stays until the engine confirmed it."""

    async def request(self, user_id: UserId, *, now: datetime) -> None: ...

    async def due(self) -> list[UserId]: ...

    async def complete(self, user_id: UserId) -> None: ...
