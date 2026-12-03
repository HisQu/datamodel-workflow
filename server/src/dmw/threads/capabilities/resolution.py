"""What a route can do, resolved from facts and overrides in one place (capabilities.md
CAP-3), so the route picker and the runner never disagree.

Each capability key resolves, in this order, to the first that says something: a project
override, the installation's override file, the host's override, what the agent or the
provider reported, what a probe showed, what finished turns showed. Facts about a model
come before facts about the whole route within one source. An estimate (provenance
`estimate`) never decides: when nothing stated says the key, it stays unknown and the
estimate is kept as its hint (D17). What nothing states stays unknown, which warns.

Facts are the reporting connector's own and scoped to one configured route of it (research
IMP-002): two routes are never assumed to serve a model the same way. Overrides speak for
an agent by its own name and for an API by its base URL host, so a team's assertion holds
on every host's PC.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.threads.capabilities.overrides import decisive_rules
from dmw.threads.domain.capability_basis import CapabilitySource, RouteUnavailability
from dmw.threads.protocol.capabilities import (
    AgentStatus,
    ApiRouteStatus,
    FactProvenance,
    FactSource,
    RouteKind,
)
from dmw.threads.protocol.turns import AgentRoute, ApiKeyRoute
from dmw.threads.protocol.values import parse_timestamp

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime

    from dmw.threads.capabilities.overrides import OverrideRule
    from dmw.threads.protocol.capabilities import (
        AgentReport,
        ApiRouteReport,
        CapabilityFact,
        CapabilityReport,
    )
    from dmw.threads.protocol.turns import AgentSetupKind, TurnRoute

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
    estimate: bool = False
    """The source passed the value on as an estimate: a hint, never a decision."""


@dataclass(frozen=True, slots=True)
class ResolvedCapability:
    key: str
    decided: CapabilityClaim | None
    """`None`: nothing stated says it, or overrides of the same source and specificity
    disagree, so it is unknown."""
    other_claims: tuple[CapabilityClaim, ...]
    """What later sources say, shown next to the decision when they disagree."""
    hint: CapabilityClaim | None = None
    """The first estimate, when nothing stated decides: shown, never matched."""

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
    unavailable_reason: RouteUnavailability | None
    route_identity: str | None
    """The agent's own name, or the API's base URL host: what overrides match."""
    capabilities: Mapping[str, ResolvedCapability]

    def resolved(self, key: str) -> ResolvedCapability | None:
        return self.capabilities.get(key)


def route_capabilities(
    route: TurnRoute,
    report: CapabilityReport,
    rules: Sequence[OverrideRule],
    setup: AgentSetupKind | None = None,
) -> RouteCapabilities:
    """`setup`: the turn's agent setup, whose login decides (connector.md TA-5b); `None`, the
    agent's default setup, as the Connectors page shows it."""
    unavailable = route_unavailability(route, report, setup)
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
        # Statements and estimates are selected apart (R3-2): an estimate never hides a
        # statement of the same source, however specific or recent it is.
        for provenance in (FactProvenance.STATED, FactProvenance.ESTIMATE):
            for key, fact in _facts_of_source(
                report.facts,
                fact_source,
                route_kind,
                route_id,
                route.model_id,
                provenance=provenance,
            ).items():
                claims.setdefault(key, []).append(
                    CapabilityClaim(
                        fact.value,
                        source,
                        parse_timestamp(fact.observed_at),
                        fact.evidence,
                        None,
                        estimate=provenance is FactProvenance.ESTIMATE,
                    )
                )
    return RouteCapabilities(
        available=True,
        unavailable_reason=None,
        route_identity=identity,
        capabilities={
            key: _resolved(key, ordered, conflicted=key in conflicts)
            for key, ordered in claims.items()
        },
    )


def _resolved(key: str, ordered: list[CapabilityClaim], *, conflicted: bool) -> ResolvedCapability:
    """The first stated claim decides; an estimate is only the hint of an unknown (D17)."""
    if conflicted:
        return ResolvedCapability(key=key, decided=None, other_claims=tuple(ordered))
    decided = next((claim for claim in ordered if not claim.estimate), None)
    if decided is None:
        return ResolvedCapability(key=key, decided=None, other_claims=(), hint=ordered[0])
    others = tuple(claim for claim in ordered if claim is not decided and not claim.estimate)
    return ResolvedCapability(key=key, decided=decided, other_claims=others)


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


_AGENT_UNAVAILABILITY: Final = {
    AgentStatus.NOT_INSTALLED: RouteUnavailability.NOT_INSTALLED,
    AgentStatus.NOT_LOGGED_IN: RouteUnavailability.NOT_LOGGED_IN,
    AgentStatus.FAILED: RouteUnavailability.FAILED,
}


def agent_unavailability(
    agent: AgentReport | None, setup: AgentSetupKind | None = None
) -> RouteUnavailability | None:
    """Why the agent can't run turns with `setup` now, by default its default setup's;
    `None` when it can."""
    if agent is None:
        return RouteUnavailability.NOT_INSTALLED
    return _AGENT_UNAVAILABILITY.get(agent.status if setup is None else agent.status_for(setup))


def api_route_unavailability(api_route: ApiRouteReport | None) -> RouteUnavailability | None:
    """Why the API-key route can't run turns now; `None` when it can."""
    if api_route is None:
        return RouteUnavailability.FAILED
    if not api_route.key_present:
        return RouteUnavailability.NO_KEY
    if api_route.status is not ApiRouteStatus.READY:
        return RouteUnavailability.FAILED
    if api_route.provider_status is not None and api_route.provider_status.state.blocks_turns:
        return RouteUnavailability.BLOCKED
    return None


def route_unavailability(
    route: TurnRoute, report: CapabilityReport, setup: AgentSetupKind | None = None
) -> RouteUnavailability | None:
    """Why `report`'s connector can't run `route` for a turn with agent `setup` now (`None`:
    the agent's default setup); `None` when it can."""
    match route:
        case AgentRoute():
            agent = next((a for a in report.agents if a.agent_id == route.agent_id), None)
            if (unavailable := agent_unavailability(agent, setup)) is not None or agent is None:
                return unavailable
            offered = {model.model_id for model in agent.models}
            if route.model_id is not None and offered and route.model_id not in offered:
                return RouteUnavailability.MODEL_UNAVAILABLE
            return None
        case ApiKeyRoute():
            api_route = report.api_route(route.route_id)
            if (unavailable := api_route_unavailability(api_route)) is not None:
                return unavailable
            if api_route is None or all(
                model.model_id != route.model_id for model in api_route.models
            ):
                return RouteUnavailability.MODEL_UNAVAILABLE
            return None


def _route_key(route: TurnRoute) -> tuple[str, str]:
    match route:
        case AgentRoute():
            return RouteKind.AGENT.value, route.agent_id
        case ApiKeyRoute():
            return RouteKind.API_KEY.value, route.route_id


def _facts_of_source(  # noqa: PLR0913 - one selection, its filters by name
    facts: Sequence[CapabilityFact],
    source: FactSource,
    route_kind: str,
    route_id: str,
    model_id: str | None,
    *,
    provenance: FactProvenance,
) -> dict[str, CapabilityFact]:
    """Per key, the latest fact of one source and provenance: about the model if there is
    one, else about the route. An agent's default model has route facts only."""
    model_facts: dict[str, CapabilityFact] = {}
    route_facts: dict[str, CapabilityFact] = {}
    for fact in facts:
        subject = fact.subject
        if (
            fact.source is not source
            or fact.provenance is not provenance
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
