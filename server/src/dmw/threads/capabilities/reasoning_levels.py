"""Which reasoning level an agent turn runs with (Johannes, 3 Nov 16:51; F106): the Run's own
choice; for "Standard", the host's preferred level for the agent, else the installation's
(module A's settings); each only where the agent offers it, as its PC reported at run time,
else the agent's own.

The report lists the levels of the LLM an agent's session starts with (`AgentReport.
reasoning_efforts`), in the agent's own order, lowest first, as the pinned adapters list them.
That list is the latest probe session's, and a turn's own session may offer fewer: so
"Standard" is a preference, never a demand. It goes to the PC as the preferred level and the
reported levels below it (`AgentRoute.preferred_reasoning_efforts`); the PC runs the first its
session offers, else the agent's own, and reports the level that ran (`AgentRan`). A level the
Run chose itself is a demand: the PC refuses a turn whose session does not offer it, and a
settings change refuses one the report does not list (`require_offered_efforts`). Pure: the turn
builder, the route options and the settings change call it with their own report.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.protocol.turns import AgentRoute, AgentSessionMode

if TYPE_CHECKING:
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.ports import PreferredReasoningLevels
    from dmw.threads.protocol.capabilities import AgentReport, CapabilityReport, OfferedEffort
    from dmw.threads.protocol.turns import TurnRoute


def _default_llm_agent(route: AgentRoute, report: CapabilityReport | None) -> AgentReport | None:
    """The route's agent, where the route runs its default LLM, whose levels the report lists."""
    agent = next(
        (agent for agent in (report.agents if report else ()) if agent.agent_id == route.agent_id),
        None,
    )
    if agent is None or route.model_id not in {None, agent.default_model_id}:
        return None
    return agent


def standard_effort_preference(
    route: AgentRoute, report: CapabilityReport | None, preferred: PreferredReasoningLevels
) -> tuple[str, ...]:
    """What "Standard" asks `route` to run with: the first preferred level the agent reports
    for its default LLM, then the reported levels below it, nearest first. Empty keeps the
    agent's own: no preferred level is reported, so none has a known place among the levels."""
    agent = _default_llm_agent(route, report)
    if agent is None:
        return ()
    offered = [effort.effort_id for effort in agent.reasoning_efforts]
    levels = (preferred.personal.get(route.agent_id), preferred.installation.get(route.agent_id))
    level = next((level for level in levels if level is not None and level in offered), None)
    if level is None:
        return ()
    return tuple(reversed(offered[: offered.index(level) + 1]))


def standard_reasoning_effort(
    route: AgentRoute, report: CapabilityReport | None, preferred: PreferredReasoningLevels
) -> str | None:
    """The level "Standard" asks `route` to run with first; `None` keeps the agent's own."""
    return next(iter(standard_effort_preference(route, report, preferred)), None)


def unoffered_effort(
    route: TurnRoute, report: CapabilityReport | None
) -> list[OfferedEffort] | None:
    """The levels the agent reports, when `route` chose one of its own that is not among
    them; `None` when the choice is offered, or its offer is unknown (no report, or an LLM
    other than the agent's default), which the PC then decides at the turn."""
    if not isinstance(route, AgentRoute) or route.reasoning_effort is None:
        return None
    agent = _default_llm_agent(route, report)
    if agent is None or any(
        effort.effort_id == route.reasoning_effort for effort in agent.reasoning_efforts
    ):
        return None
    return list(agent.reasoning_efforts)


def require_offered_efforts(
    before: ThreadSettings, after: ThreadSettings, report: CapabilityReport | None
) -> None:
    """A reasoning level the host newly chose in `after` is one the host's PC reports, else
    `model_unavailable` naming the offered levels, when they choose it rather than at the
    turn. A route kept from `before` is not judged again."""
    kept = before.every_route()
    for route in after.every_route():
        offered = None if route in kept else unoffered_effort(route, report)
        if offered is not None and isinstance(route, AgentRoute):
            raise DmwError(
                ErrorCode.MODEL_UNAVAILABLE,
                f'The agent does not offer the reasoning effort "{route.reasoning_effort}".',
                details={
                    "agent_id": route.agent_id,
                    "reasoning_effort": route.reasoning_effort,
                    "offered_efforts": [effort.effort_id for effort in offered],
                },
            )


def with_preferred_effort(
    route: TurnRoute,
    report: CapabilityReport | None,
    preferred: PreferredReasoningLevels,
    *,
    session: AgentSessionMode | None = None,
) -> TurnRoute:
    """`route` as a turn runs it: the Run's own level kept; for "Standard", the preference,
    always this one's, whatever a caller put there. A resumed session (`session`) runs the LLM
    it ran before, which the report may not list levels for: it keeps its own level."""
    if not isinstance(route, AgentRoute):
        return route
    standard = route.reasoning_effort is None and session is not AgentSessionMode.RESUME
    preference = standard_effort_preference(route, report, preferred) if standard else ()
    return route.model_copy(update={"preferred_reasoning_efforts": list(preference)})
