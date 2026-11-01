"""Routes of process authoring for the web forms (authoring-ui AU-9): definition validation
and the step catalogue. Its MCP catalogue and content route body coupling is baselined
debt to remove."""

from __future__ import annotations

from typing import Final

from dmw.api.routes.process_authoring.definitions import process_authoring_router

PROCESS_AUTHORING_ROUTERS: Final = (process_authoring_router,)

__all__ = ["PROCESS_AUTHORING_ROUTERS"]
