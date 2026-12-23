"""What `ConnectorPairingService` answers, apart from how it decides: a started device
authorization, a poll's status, an issued pairing ticket and the account it pairs with."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from dmw.accounts.domain.connectors import (
        DeviceAuthorization,
        DevicePollStatus,
        PairingTicket,
        UserCode,
    )
    from dmw.accounts.domain.credentials import SecretToken
    from dmw.accounts.domain.users import User
    from dmw.kernel.ids import ConnectorId


@dataclass(frozen=True, slots=True, kw_only=True)
class StartedDeviceAuthorization:
    """Shown to the connector once: the device code is its secret for polling."""

    authorization: DeviceAuthorization
    device_code: SecretToken
    user_code: UserCode
    poll_interval: timedelta


@dataclass(frozen=True, slots=True, kw_only=True)
class IssuedPairingTicket:
    """Shown to the browser that made it once: the secret goes into its link."""

    ticket: PairingTicket
    secret: SecretToken


@dataclass(frozen=True, slots=True, kw_only=True)
class PairingTicketHolder:
    """The account a ticket pairs with, which the connector app shows before connecting."""

    user: User
    expires_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class DevicePollResult:
    status: DevicePollStatus
    connector_id: ConnectorId | None
    """Set once approved."""
    poll_interval: timedelta
