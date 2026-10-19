"""Which connectors are online, and since when others are not (threads.md T-8).

Kept in memory by the connector hub of this process: a connector is online while its
authenticated connection is open. After a restart every connector counts as offline from
the moment the server started, so the host grace runs from there.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, final

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import ConnectorId, UserId


@dataclass(frozen=True, slots=True)
class OnlineConnector:
    connector_id: ConnectorId
    user_id: UserId
    connection_id: str
    since: datetime


@final
class ConnectorPresence:
    __slots__ = ("_offline_since", "_online", "_started_at")

    def __init__(self, started_at: datetime) -> None:
        self._online: dict[ConnectorId, OnlineConnector] = {}
        self._offline_since: dict[ConnectorId, datetime] = {}
        self._started_at = started_at

    def came_online(self, connector: OnlineConnector) -> None:
        self._online[connector.connector_id] = connector
        self._offline_since.pop(connector.connector_id, None)

    def went_offline(self, connector_id: ConnectorId, connection_id: str, now: datetime) -> bool:
        """Mark offline if `connection_id` is still its connection; False if a newer
        connection replaced it."""
        current = self._online.get(connector_id)
        if current is None or current.connection_id != connection_id:
            return False
        del self._online[connector_id]
        self._offline_since[connector_id] = now
        return True

    def online(self, connector_id: ConnectorId) -> OnlineConnector | None:
        return self._online.get(connector_id)

    def is_online(self, connector_id: ConnectorId) -> bool:
        return connector_id in self._online

    def offline_since(self, connector_id: ConnectorId) -> datetime:
        """When it went offline; the server's start if it never was online since."""
        return self._offline_since.get(connector_id, self._started_at)
