"""Authenticating a connector on every connection by a signed challenge (ADR-0009).

The hub asks for a challenge when a connector connects and sends its nonce. The connector
signs `dmw-connector-auth/1`, this server's origin, its connector ID and the nonce with its
device key. A challenge is used once, whatever the outcome, and only within its lifetime,
so a recorded signature cannot be replayed. Failures say nothing about why
(`authentication_required`), except to a true key holder whose device was revoked.

Challenges are kept in memory: each belongs to one connection of this process.
"""

from __future__ import annotations

import base64
import secrets
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.accounts.domain.connectors import (
    ED25519_SIGNATURE_BYTES,
    ConnectorDeviceState,
    connector_signing_input,
    decoded_base64url,
)
from dmw.accounts.domain.permissions import Principal
from dmw.accounts.domain.users import AccountState
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.connectors import ConnectorDevice
    from dmw.accounts.persistence.ports import AccountRecords
    from dmw.accounts.ports import Clock, SignatureVerifier
    from dmw.accounts.services.connector_policy import ConnectorPolicy
    from dmw.kernel.ids import ConnectorId

NONCE_BYTES: Final = 32
MAXIMUM_OPEN_CHALLENGES: Final = 10_000


@dataclass(frozen=True, slots=True)
class ConnectorChallenge:
    nonce: str
    """32 random bytes, base64url without padding."""
    server_origin: str
    issued_at: datetime
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class AuthenticatedConnector:
    connector: ConnectorDevice
    principal: Principal


def _authentication_required() -> DmwError:
    return DmwError(ErrorCode.AUTHENTICATION_REQUIRED, "The connector could not be authenticated.")


@final
class ConnectorAuthenticationService:
    __slots__ = ("_clock", "_open_challenges", "_policy", "_signatures", "_storage")

    def __init__(
        self,
        *,
        storage: AccountRecords,
        signatures: SignatureVerifier,
        clock: Clock,
        policy: ConnectorPolicy,
    ) -> None:
        self._storage = storage
        self._signatures = signatures
        self._clock = clock
        self._policy = policy
        self._open_challenges: dict[str, datetime] = {}

    def issue_challenge(self) -> ConnectorChallenge:
        """A fresh challenge for one connection, valid for the authentication timeout."""
        server_origin = self._policy.require_server_origin()
        now = self._clock.now()
        self._forget_expired(now)
        if len(self._open_challenges) >= MAXIMUM_OPEN_CHALLENGES:
            raise DmwError(
                ErrorCode.RATE_LIMITED, "Too many connectors are authenticating; try again soon."
            )
        nonce = base64.urlsafe_b64encode(secrets.token_bytes(NONCE_BYTES)).rstrip(b"=").decode()
        expires_at = now + self._policy.challenge_lifetime
        self._open_challenges[nonce] = expires_at
        return ConnectorChallenge(
            nonce=nonce, server_origin=server_origin, issued_at=now, expires_at=expires_at
        )

    async def authenticate(
        self, *, nonce: str, connector_id: ConnectorId, signature: str
    ) -> AuthenticatedConnector:
        """The connector and its user, if it signed this open challenge with its key.

        `AUTHENTICATION_REQUIRED` for anything wrong; `CONNECTOR_REVOKED` for a valid
        signature of a revoked device."""
        expires_at = self._open_challenges.pop(nonce, None)
        now = self._clock.now()
        if expires_at is None or now >= expires_at:
            raise _authentication_required()
        try:
            signature_bytes = decoded_base64url(
                signature, field_name="signature", expected_bytes=ED25519_SIGNATURE_BYTES
            )
        except DmwError as error:
            raise _authentication_required() from error
        connector = await self._storage.connector_devices.find_by_id(connector_id)
        if connector is None or not self._signatures.verify(
            public_key=connector.device.public_key.raw,
            message=connector_signing_input(
                server_origin=self._policy.require_server_origin(),
                connector_id=connector_id,
                nonce=nonce,
            ),
            signature=signature_bytes,
        ):
            raise _authentication_required()
        if connector.state is ConnectorDeviceState.REVOKED:
            raise DmwError(ErrorCode.CONNECTOR_REVOKED, "This connector was revoked.")
        user = await self._storage.users.find_by_id(connector.user_id)
        if user is None or user.state is not AccountState.ACTIVE:
            raise _authentication_required()
        return AuthenticatedConnector(
            connector=connector,
            principal=Principal(user_id=user.id, account_role=user.account_role),
        )

    async def active_connector(self, connector_id: ConnectorId) -> ConnectorDevice | None:
        """The device if it is active and its user enabled, for re-checks while connected."""
        connector = await self._storage.connector_devices.find_by_id(connector_id)
        if connector is None or connector.state is not ConnectorDeviceState.ACTIVE:
            return None
        user = await self._storage.users.find_by_id(connector.user_id)
        return connector if user is not None and user.state is AccountState.ACTIVE else None

    def _forget_expired(self, now: datetime) -> None:
        expired = [
            nonce for nonce, expires_at in self._open_challenges.items() if now >= expires_at
        ]
        for nonce in expired:
            del self._open_challenges[nonce]
