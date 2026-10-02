"""Installed connection route policy, shared by prepare, catalogue and dispatch."""

from __future__ import annotations
from typing import Literal
from ..connections.models import ConnectionUnavailable
from datamodel_workflow.core.usage import ConnectionRoutingPolicy
from datamodel_workflow.generation.context import CompletionSelection

from .completion_config import SYNTHETIC_COMPLETIONS

ConnectionRoute = Literal["personal", "installation", "local"]


def connection_route(connection_id: str, connection_mode: str) -> ConnectionRoute:
    if connection_mode == "local":
        return "local"
    return "installation" if connection_id == "installation" else "personal"


def require_route(route: ConnectionRoute, policy: ConnectionRoutingPolicy) -> None:
    if route not in policy.allowed_routes:
        raise ConnectionUnavailable(
            "connection_route_not_permitted", code="connection.route.not_permitted"
        )


def require_selection_route(
    selection: CompletionSelection | None, policy: ConnectionRoutingPolicy
) -> ConnectionRoute | None:
    if selection is None or selection.provider in SYNTHETIC_COMPLETIONS:
        return None
    route = connection_route(selection.connection_id, selection.connection_mode)
    require_route(route, policy)
    return route
