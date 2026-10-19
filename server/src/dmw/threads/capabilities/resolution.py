"""What a route can do, resolved from facts and overrides in one place (capabilities.md
CAP-3), so the route picker and the runner never disagree.

Each capability key resolves, in this order, to the first that says something: a project
override, the installation's override file, the host's override, what the agent or the
provider reported, what a probe showed, what finished turns showed. Facts about a model
come before facts about the whole route within one source. What nothing says stays
unknown; unknown counts as missing when a requirement is matched.

Facts are the reporting connector's own and scoped to one configured route of it (research
IMP-002): two routes are never assumed to serve a model the same way. Overrides speak for
an agent by its own name and for an API by its base URL host, so a team's assertion holds
on every host's PC.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.threads.capabilities.overrides import decisive_rules
from dmw.threads.connector_hub.protocol.capabilities import (
    AgentStatus,
    ApiRouteStatus,
    FactSource,
    RouteKind,
)
from dmw.threads.connector_hub.protocol.turns import AgentRoute, ApiKeyRoute
from dmw.threads.connector_hub.protocol.values import parse_timestamp
from dmw.threads.domain.capability_basis import CapabilitySource

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime

    from dmw.threads.capabilities.overrides import OverrideRule
    from dmw.threads.connector_hub.protocol.capabilities import CapabilityFact, CapabilityReport
    from dmw.threads.connector_hub.protocol.turns import TurnRoute

FACT_SOURCES: Final = (
    (FactSource.OVERRIDE_HOST, CapabilitySource.OVERRIDE_HOST),
    (FactSource.REPORTED, CapabilitySource.REPORTED),
    (FactSource.PROBED, CapabilitySource.PROBED),
    (FactSource.OBSERVED, CapabilitySource.OBSERVED),
)
"""The connector's sources, in resolution order after the server's overrides."""


@dataclass(frozen=True, slots=True)
class CapabilityClaim:
    """One source's say about one key."""

    value: bool | int | str
    source: CapabilitySource
    observed_at: datetime | None
    evidence: str
    override: str | None


@dataclass(frozen=True, slots=True)
class ResolvedCapability:
    key: str
    decided: CapabilityClaim | None
    """`None`: overrides of the same source and specificity disagree, so it is unknown."""
    other_claims: tuple[CapabilityClaim, ...]
    """What later sources say, shown next to the decision when they disagree."""

    @property
    def value(self) -> bool | int | str | None:
        return self.decided.value if self.decided is not None else None

    @property
    def disagreeing(self) -> tuple[CapabilityClaim, ...]:
        return tuple(claim for claim in self.other_claims if claim.value != self.value)


@dataclass(frozen=True, slots=True)
class RouteCapabilities:
    """What DMW knows about one route on one connector."""

    available: bool
    """The agent or API route is ready and offers the model."""
    unavailable_reason: str | None
    route_identity: str | None
    """The agent's own name, or the API's base URL host: what overrides match."""
    capabilities: Mapping[str, ResolvedCapability]

    def resolved(self, key: str) -> ResolvedCapability | None:
        return self.capabilities.get(key)


def route_capabilities(
    route: TurnRoute, report: CapabilityReport, rules: Sequence[OverrideRule]
) -> RouteCapabilities:
    unavailable = _unavailability(route, report)
    if unavailable is not None:
        return RouteCapabilities(
            available=False, unavailable_reason=unavailable, route_identity=None, capabilities={}
        )
    identity = route_identity(route, report)
    route_kind, route_id = _route_key(route)
    claims: dict[str, list[CapabilityClaim]] = {}
    conflicts: set[str] = set()
    for source in (CapabilitySource.OVERRIDE_PROJECT, CapabilitySource.OVERRIDE_INSTALLATION):
        of_source = [rule for rule in rules if rule.source is source]
        for key, decisive in decisive_rules(
            of_source, route_kind, identity, route.model_id
        ).items():
            if len({rule.value for rule in decisive}) > 1 and key not in claims:
                conflicts.add(key)
            rule = decisive[0]
            claims.setdefault(key, []).append(
                CapabilityClaim(rule.value, source, None, _override_evidence(rule), rule.reference)
            )
    for fact_source, source in FACT_SOURCES:
        for key, fact in _facts_of_source(
            report.facts, fact_source, route_kind, route_id, route.model_id
        ).items():
            claims.setdefault(key, []).append(
                CapabilityClaim(
                    fact.value, source, parse_timestamp(fact.observed_at), fact.evidence, None
                )
            )
    return RouteCapabilities(
        available=True,
        unavailable_reason=None,
        route_identity=identity,
        capabilities={
            key: ResolvedCapability(
                key=key,
                decided=None if key in conflicts else ordered[0],
                other_claims=tuple(ordered[1:]) if key not in conflicts else tuple(ordered),
            )
            for key, ordered in claims.items()
        },
    )


def route_identity(route: TurnRoute, report: CapabilityReport) -> str:
    """What overrides name a route by: the agent's own name, or the API's host."""
    match route:
        case AgentRoute():
            agent = next((a for a in report.agents if a.agent_id == route.agent_id), None)
            if agent is not None and agent.agent_info is not None:
                return agent.agent_info.name
            return route.agent_id
        case ApiKeyRoute():
            api_route = report.api_route(route.route_id)
            return api_route.base_url_host if api_route is not None else route.route_id


def offered_routes(report: CapabilityReport) -> list[TurnRoute]:
    """Every route a report offers: each agent with its default model and each model it
    listed, and each API route with each model it listed."""
    routes: list[TurnRoute] = []
    for agent in report.agents:
        routes.append(AgentRoute(kind="agent", agent_id=agent.agent_id, model_id=None))
        routes.extend(
            AgentRoute(kind="agent", agent_id=agent.agent_id, model_id=model.model_id)
            for model in agent.models
        )
    for api_route in report.api_routes:
        routes.extend(
            ApiKeyRoute(kind="api_key", route_id=api_route.route_id, model_id=model.model_id)
            for model in api_route.models
        )
    return routes


def _unavailability(route: TurnRoute, report: CapabilityReport) -> str | None:  # noqa: PLR0911 - each observed fact can rule a route out
    match route:
        case AgentRoute():
            agent = next((a for a in report.agents if a.agent_id == route.agent_id), None)
            if agent is None or agent.status is not AgentStatus.READY:
                return "agent_unavailable"
            offered = {model.model_id for model in agent.models}
            if route.model_id is not None and offered and route.model_id not in offered:
                return "model_unavailable"
            return None
        case ApiKeyRoute():
            api_route = report.api_route(route.route_id)
            if api_route is None or api_route.status is not ApiRouteStatus.READY:
                return "agent_unavailable"
            if not api_route.key_present:
                return "agent_unavailable"
            if all(model.model_id != route.model_id for model in api_route.models):
                return "model_unavailable"
            return None


def _route_key(route: TurnRoute) -> tuple[str, str]:
    match route:
        case AgentRoute():
            return RouteKind.AGENT.value, route.agent_id
        case ApiKeyRoute():
            return RouteKind.API_KEY.value, route.route_id


def _facts_of_source(
    facts: Sequence[CapabilityFact],
    source: FactSource,
    route_kind: str,
    route_id: str,
    model_id: str | None,
) -> dict[str, CapabilityFact]:
    """Per key, the latest fact of one source: about the model if there is one, else about
    the route. An agent's default model has route facts only."""
    model_facts: dict[str, CapabilityFact] = {}
    route_facts: dict[str, CapabilityFact] = {}
    for fact in facts:
        subject = fact.subject
        if (
            fact.source is not source
            or subject.route_kind.value != route_kind
            or subject.route_id != route_id
        ):
            continue
        if subject.model_id is None:
            target = route_facts
        elif model_id is not None and subject.model_id == model_id:
            target = model_facts
        else:
            continue
        known = target.get(fact.key)
        if known is None or fact.observed_at > known.observed_at:
            target[fact.key] = fact
    return {**route_facts, **model_facts}


def _override_evidence(rule: OverrideRule) -> str:
    where = "project override" if rule.reference is not None else "installation override"
    text = f"{where}: {rule.note}" if rule.note else where
    return text[:400]
