"""Routes of connectors: pairing by device authorization and managing connectors (module
A's records; connector-protocol.md, Pairing), and the connectors' WebSocket (module C's
hub)."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.connectors.pairing import connectors_router
from dmw.api.routes.connectors.socket import connector_socket_router

CONNECTORS_ROUTERS: Final = (connectors_router, connector_socket_router)

__all__ = ["CONNECTORS_ROUTERS"]
