"""Which reasoning level an agent turn runs with (Johannes, 3 Nov 16:51; F106): the Run's own
choice; for "Standard", the host's preferred level for the agent, else the installation's
(module A's settings); each only where the agent offers it, as its PC reported at run time,
else the agent's own.

The report lists the levels of the LLM an agent's session starts with (`AgentReport.
reasoning_efforts`); the PC refuses a turn whose level the session doesn't offer. So a
preferred level applies only to the agent's default LLM, whose offer is known, and never
fails a turn. Pure: the turn builder and the route options call it with their own report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from dmw.threads.protocol.turns import AgentRoute, AgentSessionMode

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.protocol.turns import TurnRoute


@dataclass(frozen=True, slots=True)
class PreferredReasoningLevels:
    """Module A's preferred levels, by agent ID: the person's, then the installation's."""

    personal: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    installation: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))


NO_PREFERRED_LEVELS = PreferredReasoningLevels()


def standard_reasoning_effort(
    route: AgentRoute, report: CapabilityReport | None, preferred: PreferredReasoningLevels
) -> str | None:
    """The level "Standard" runs `route` with: the first preferred level the agent offers for
    its default LLM; `None` keeps the agent's own."""
    agent = next(
        (agent for agent in (report.agents if report else ()) if agent.agent_id == route.agent_id),
        None,
    )
    if agent is None or route.model_id not in {None, agent.default_model_id}:
        return None
    offered = {effort.effort_id for effort in agent.reasoning_efforts}
    levels = (preferred.personal.get(route.agent_id), preferred.installation.get(route.agent_id))
    return next((level for level in levels if level is not None and level in offered), None)


def with_preferred_effort(
    route: TurnRoute,
    report: CapabilityReport | None,
    preferred: PreferredReasoningLevels,
    *,
    session: AgentSessionMode | None = None,
) -> TurnRoute:
    """`route` as a turn runs it: the Run's own level kept; for "Standard", the preferred one.
    A resumed session (`session`) runs the LLM it ran before, which the report may not list
    levels for: it keeps its own level."""
    if (
        not isinstance(route, AgentRoute)
        or route.reasoning_effort is not None
        or session is AgentSessionMode.RESUME
    ):
        return route
    effort = standard_reasoning_effort(route, report, preferred)
    return route if effort is None else route.model_copy(update={"reasoning_effort": effort})
