"""HTTP routes of connectors: pairing by device authorization and managing connectors
(module A's records; connector-protocol.md, Pairing)."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.connectors.pairing import connectors_router

CONNECTORS_ROUTERS: Final = (connectors_router,)

__all__ = ["CONNECTORS_ROUTERS"]
