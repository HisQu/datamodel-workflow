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
    __slots__ = ("_last_seen", "_offline_since", "_online", "_started_at")

    def __init__(self, started_at: datetime) -> None:
        self._online: dict[ConnectorId, OnlineConnector] = {}
        self._last_seen: dict[ConnectorId, datetime] = {}
        self._offline_since: dict[ConnectorId, datetime] = {}
        self._started_at = started_at

    def came_online(self, connector: OnlineConnector) -> None:
        self._online[connector.connector_id] = connector
        self._last_seen[connector.connector_id] = connector.since
        self._offline_since.pop(connector.connector_id, None)

    def seen(self, connector_id: ConnectorId, at: datetime) -> None:
        """A message arrived from the online connector."""
        if connector_id in self._online:
            self._last_seen[connector_id] = at

    def last_seen_at(self, connector_id: ConnectorId) -> datetime | None:
        """When the online connector last sent a message; `None` while offline."""
        return self._last_seen.get(connector_id) if connector_id in self._online else None

    def went_offline(self, connector_id: ConnectorId, connection_id: str, now: datetime) -> bool:
        """Mark offline if `connection_id` is still its connection; False if a newer
        connection replaced it."""
        current = self._online.get(connector_id)
        if current is None or current.connection_id != connection_id:
            return False
        del self._online[connector_id]
        self._last_seen.pop(connector_id, None)
        self._offline_since[connector_id] = now
        return True

    def online(self, connector_id: ConnectorId) -> OnlineConnector | None:
        return self._online.get(connector_id)

    def online_of(self, user_id: UserId) -> list[OnlineConnector]:
        """The user's online connectors, in the order they came online."""
        return [connector for connector in self._online.values() if connector.user_id == user_id]

    def is_online(self, connector_id: ConnectorId) -> bool:
        return connector_id in self._online

    def offline_since(self, connector_id: ConnectorId) -> datetime:
        """When it went offline; the server's start if it never was online since."""
        return self._offline_since.get(connector_id, self._started_at)
