"""F55, F67: the route a Thread goes live on when its host chose none, decided as the hosting
form decides it (Sol round 1, S3): the connector's only ready route that runs every turn;
with only the default memory tools, a route without tools still fits and they come off.
Pure, over fictional route options."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from dmw.threads import AgentRoute, ApiKeyRoute
from dmw.threads.services.thread_reads.route_options import (
    RouteOption,
    RouteOptionListing,
    TurnFit,
    automatic_route,
)

if TYPE_CHECKING:
    from dmw.threads.capabilities.matching import RequirementEvaluation
    from dmw.threads.capabilities.resolution import RouteCapabilities
    from dmw.threads.protocol.turns import TurnRoute

TEXT_ONLY = ApiKeyRoute(kind="api_key", route_id="fictional", model_id="text-only-1")
AGENT = AgentRoute(kind="agent", agent_id="fake", model_id=None)


def _evaluation(capability: str, *, met: bool) -> RequirementEvaluation:
    return cast(
        "RequirementEvaluation",
        SimpleNamespace(capability=capability, met=met, blocks=not met),
    )


def _option(route: TurnRoute, *, reply_has_tools: bool) -> RouteOption:
    reply = TurnFit(
        step_key=None,
        evaluations=(
            _evaluation("text", met=True),
            _evaluation("tools", met=reply_has_tools),
        ),
    )
    return RouteOption(
        route=route,
        capabilities=cast("RouteCapabilities", SimpleNamespace(available=True)),
        fits=(reply,),
    )


def _listing(*options: RouteOption) -> RouteOptionListing:
    return RouteOptionListing(options=options, report_received_at=None, overrides_used=())


def test_a_route_without_tools_fits_when_the_reply_tools_are_only_the_defaults() -> None:
    listing = _listing(_option(TEXT_ONLY, reply_has_tools=False))

    assert automatic_route(listing, only_default_reply_tools=True) == (TEXT_ONLY, True)
    assert automatic_route(listing, only_default_reply_tools=False) is None


def test_the_only_ready_route_is_chosen_and_with_several_the_host_chooses() -> None:
    agent = _option(AGENT, reply_has_tools=True)
    chosen_model = _option(
        AgentRoute(kind="agent", agent_id="fake", model_id="m"), reply_has_tools=True
    )

    assert automatic_route(_listing(agent, chosen_model), only_default_reply_tools=True) == (
        AGENT,
        False,
    )
    two = _listing(agent, _option(TEXT_ONLY, reply_has_tools=False))
    assert automatic_route(two, only_default_reply_tools=True) is None
