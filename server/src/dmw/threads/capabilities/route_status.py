"""Which of a Thread's allowed routes a turn runs on, by the routes' provider status (Q-93).

GTA tells the connector, per API-key route, whether the key was refused or the credit is
used up; the connector reports it with the route. A turn skips such a route and falls back
to the next route the Thread allows: its own route, then the host's fallback routes, in
order. Every other route, and an agent route, is taken as it is.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.connector_hub.protocol.capabilities import (
        CapabilityReport,
        ProviderRouteState,
    )
    from dmw.threads.connector_hub.protocol.turns import TurnRoute


@dataclass(frozen=True, slots=True)
class RouteChoice:
    route: TurnRoute
    next_route: TurnRoute | None
    """The route after it that is not blocked now, named when this one's credit runs out."""


def blocking_state(route: TurnRoute, report: CapabilityReport | None) -> ProviderRouteState | None:
    """The provider status that blocks `route`, or `None` when it may run."""
    if report is None or route.kind != "api_key":
        return None
    reported = report.api_route(route.route_id)
    status = reported.provider_status if reported is not None else None
    if status is None or not status.state.blocks_turns:
        return None
    return status.state


def choose_route(candidates: Sequence[TurnRoute], report: CapabilityReport | None) -> RouteChoice:
    """The first allowed route that is not blocked, and the next one after it."""
    if not candidates:
        raise DmwError(
            ErrorCode.CAPABILITY_MISMATCH,
            "The host has not chosen a route for this Thread yet.",
            details={"missing": ["route"]},
        )
    states = [(route, blocking_state(route, report)) for route in candidates]
    usable = [route for route, state in states if state is None]
    if not usable:
        raise DmwError(
            ErrorCode.CAPABILITY_MISMATCH,
            "Every route this Thread allows has a refused key or no credit left.",
            details={
                "missing": ["route"],
                "blocked": [
                    f"{route_label(route)}: {state.value}" for route, state in states if state
                ],
            },
        )
    return RouteChoice(route=usable[0], next_route=usable[1] if len(usable) > 1 else None)


def route_label(route: TurnRoute) -> str:
    if route.kind == "agent":
        return f"agent {route.agent_id}" + (f" ({route.model_id})" if route.model_id else "")
    return f"API route {route.route_id} ({route.model_id})"
