"""The settings connectors pair and authenticate under, shared by both services."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from datetime import timedelta


@dataclass(frozen=True, slots=True, kw_only=True)
class ConnectorPolicy:
    """Pairing and authentication settings (from `[threads.connector_hub]`)."""

    server_origin: str
    """The origin connectors sign; empty refuses pairing and connections."""
    authorization_lifetime: timedelta
    poll_interval: timedelta
    maximum_connectors_per_user: int
    challenge_lifetime: timedelta

    def require_server_origin(self) -> str:
        if not self.server_origin:
            raise DmwError(
                ErrorCode.CONFIGURATION_INVALID,
                "Connectors cannot pair or connect until threads.connector_hub.public_origin "
                "is set.",
                details={"setting": "threads.connector_hub.public_origin"},
            )
        return self.server_origin
