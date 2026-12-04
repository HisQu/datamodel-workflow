"""Which of a Thread's allowed routes a turn runs on, by the routes' provider status (Q-93).

GTA tells the connector, per API-key route, whether the key was refused or the credit is
used up; the connector reports it with the route. A turn whose own route is blocked that way
falls back to the next route the Thread allows (its own route, then the host's fallback
routes, in order) that can run the turn: ready on the host's connector and not known to lack
a capability the turn requires (`RouteRuns`). The Thread's own route is otherwise taken as it
is: a signed-out agent is no reason to fall back (Q-93's trigger is the provider's status), so
preparation refuses it and says why.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.capabilities.resolution import route_unavailability
from dmw.threads.domain.capability_basis import RouteUnavailability

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.threads.protocol.capabilities import (
        CapabilityReport,
        ProviderRouteState,
    )
    from dmw.threads.protocol.turns import AgentSetupKind, TurnRoute

type RouteRuns = Callable[[TurnRoute], bool]

ROUTE_BLOCKING_PROBLEMS: Final = frozenset(
    {
        ErrorCode.PROVIDER_INSUFFICIENT_CREDITS.identifier,
        ErrorCode.PROVIDER_AUTHENTICATION_FAILED.identifier,
    }
)
"""Problems after which the route's status blocks it (`ProviderRouteState.blocks_turns`): every
further call on it would meet them too."""
"""Whether a fallback route can run the turn; preparation's capability check decides it."""


@dataclass(frozen=True, slots=True)
class RouteChoice:
    route: TurnRoute
    next_route: TurnRoute | None
    """The route after it that could run the turn now, named when this one's credit runs out."""


def blocking_state(route: TurnRoute, report: CapabilityReport | None) -> ProviderRouteState | None:
    """The provider status that blocks `route`, or `None` when it may run."""
    if report is None or route.kind != "api_key":
        return None
    reported = report.api_route(route.route_id)
    status = reported.provider_status if reported is not None else None
    if status is None or not status.state.blocks_turns:
        return None
    return status.state


def _taken(
    candidates: Sequence[TurnRoute], report: CapabilityReport | None, runs: RouteRuns | None
) -> int | None:
    """The index of the route a turn runs on, or `None` when it has none."""
    if blocking_state(candidates[0], report) is None:
        return 0
    return _next_running(candidates, 1, report, runs)


def _next_running(
    candidates: Sequence[TurnRoute],
    start: int,
    report: CapabilityReport | None,
    runs: RouteRuns | None,
) -> int | None:
    return next(
        (
            index
            for index in range(start, len(candidates))
            if blocking_state(candidates[index], report) is None
            and (runs is None or runs(candidates[index]))
        ),
        None,
    )


def choose_route(
    candidates: Sequence[TurnRoute],
    report: CapabilityReport | None,
    runs: RouteRuns | None = None,
) -> RouteChoice:
    """The Thread's own route unless its provider blocks it, else the first allowed route
    after it that `runs`; and the next one after that which `runs`."""
    if not candidates:
        raise DmwError(
            ErrorCode.CAPABILITY_MISMATCH,
            "The host has not chosen a route for this Thread yet.",
            details={"missing": ["route"]},
        )
    taken = _taken(candidates, report, runs)
    if taken is None:
        states = [(route, blocking_state(route, report)) for route in candidates]
        raise DmwError(
            ErrorCode.CAPABILITY_MISMATCH,
            "The route this Thread runs on has a refused key or no credit left, and no other "
            "route it allows can run this turn.",
            details={
                "missing": ["route"],
                "blocked": [
                    f"{route_label(route)}: {state.value}" for route, state in states if state
                ],
                "cannot_run": [route_label(route) for route, state in states if state is None],
            },
        )
    following = _next_running(candidates, taken + 1, report, runs)
    return RouteChoice(
        route=candidates[taken],
        next_route=candidates[following] if following is not None else None,
    )


def turn_route_unavailability(
    candidates: Sequence[TurnRoute], report: CapabilityReport, setup: AgentSetupKind
) -> RouteUnavailability | None:
    """Why a turn allowed `candidates` can't run on `report`'s connector now: the route
    `choose_route` takes is unavailable as dispatch decides it (CP-11), or it has none because
    its own route is blocked and no fallback is ready. `None` when it can run, or when no
    route is chosen yet."""
    if not candidates:
        return None
    taken = _taken(
        candidates, report, lambda route: route_unavailability(route, report, setup) is None
    )
    if taken is None:
        return RouteUnavailability.BLOCKED
    return route_unavailability(candidates[taken], report, setup)


def route_label(route: TurnRoute) -> str:
    if route.kind == "agent":
        return f"agent {route.agent_id}" + (f" ({route.model_id})" if route.model_id else "")
    return f"API route {route.route_id} ({route.model_id})"
