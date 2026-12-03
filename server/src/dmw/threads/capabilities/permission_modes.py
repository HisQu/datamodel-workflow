"""Which permission mode a Run's agent turns run in (connector.md TA-3): the Run's own choice,
within what DMW lets its host do on their PC (Johannes, 2 Dec 17:22: "the DMW controls how much
the user can do on the PC that is already a must we can'T restrictit artificially, run picks
that ceiling but auto is standard").

The ceiling is no list of DMW's: it is the kinds of mode the host's agent offers there, as the
PC reports them (`AgentReport.permission_modes`), and the permission profile answers whatever the
agent asks (CN-8). A choice the report doesn't list is refused when the host makes it; one the
report can't judge (no report, no session seen yet, an agent whose modes DMW can't tell apart)
goes to the PC, which refuses a turn its agent can't run in it. Pure: the settings change, the
hand-off and the route options call it with their own report.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.protocol.capabilities import AgentProfileKind
from dmw.threads.protocol.turns import AgentRoute, AgentSetupKind

if TYPE_CHECKING:
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.protocol.capabilities import CapabilityReport, OfferedPermissionMode
    from dmw.threads.protocol.turns import PermissionModeKind, TurnRoute


def offered_permission_modes(
    route: TurnRoute, report: CapabilityReport | None, setup: AgentSetupKind
) -> tuple[OfferedPermissionMode, ...] | None:
    """The modes `route`'s agent offers on the PC to a Run in `setup`; `None` for an API-key
    route, an agent the report doesn't name, or a connector that predates the Run's choice (it
    runs the PC owner's own mode); empty while unknown. The PC sees a user-profile agent's modes
    in the user's own setup, and DMW's folder may offer others: a DMW-only Run's are unknown
    (Sol R1 F4)."""
    if not isinstance(route, AgentRoute) or report is None:
        return None
    agent = next((agent for agent in report.agents if agent.agent_id == route.agent_id), None)
    if agent is None or agent.permission_modes is None:
        return None
    if agent.profile_kind is AgentProfileKind.USER and setup is AgentSetupKind.DMW_ONLY:
        return ()
    return tuple(agent.permission_modes)


def _unoffered(
    mode: PermissionModeKind,
    route: TurnRoute,
    report: CapabilityReport | None,
    setup: AgentSetupKind,
) -> tuple[OfferedPermissionMode, ...] | None:
    """The modes the agent offers, when they are known and `mode` is not among them."""
    offered = offered_permission_modes(route, report, setup)
    if not offered or any(choice.kind is mode for choice in offered):
        return None
    return offered


def require_offered_permission_mode(
    before: ThreadSettings | None, after: ThreadSettings, report: CapabilityReport | None
) -> None:
    """The permission mode `after` chooses is one each newly chosen agent route's agent offers
    on the PC `report` is of, else `agent_unavailable` (`permission_mode_unavailable`) naming
    the offered kinds, when the host chooses it rather than at the turn. A mode and route kept
    from `before` on the same PC are not judged again; `None` for a PC the Run newly runs on
    (an attach, a hand-off, a batch), where nothing is kept."""
    same_mode = before is not None and (before.permission_mode, before.agent_setup) == (
        after.permission_mode,
        after.agent_setup,
    )
    kept = before.every_route() if before is not None and same_mode else ()
    for route in after.every_route():
        offered = (
            None
            if route in kept
            else _unoffered(after.permission_mode, route, report, after.agent_setup)
        )
        if offered is not None and isinstance(route, AgentRoute):
            raise DmwError(
                ErrorCode.AGENT_UNAVAILABLE,
                "The agent does not offer this permission mode on the host's PC.",
                details={
                    "reason": "permission_mode_unavailable",
                    "agent_id": route.agent_id,
                    "permission_mode": after.permission_mode.value,
                    "offered_permission_modes": [choice.kind.value for choice in offered],
                },
            )
