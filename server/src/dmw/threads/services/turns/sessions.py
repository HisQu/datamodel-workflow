"""Agent sessions and capabilities at preparation (threads.md T-5, T-4; capabilities.md
CAP-3).

A request continues the attached connector's active session for this Thread when route,
permission profile and skill servers are the same and its MCP token outlives the turn;
otherwise it is `fresh`. Isolated steps always get a new session. Before a turn is
requested, the attached connector's latest report must show that the route is ready and
the profile exists and allows the skill servers, and no requirement may be known to fall
short (`capability_mismatch` names what is lacking). An unknown requirement only warns
(D17). The turn records what it was matched on, unknown requirements too.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ConnectorId, ThreadId
from dmw.threads.preparation.talk_turns import planned_agent_setup
from dmw.threads.preparation.turn_builder import FallbackTooLarge
from dmw.threads.preparation.turn_policy import reply_requirements
from dmw.threads.protocol.capabilities import ItemToolsWorkspace
from dmw.threads.protocol.turns import AgentSessionMode, AgentSessionRequest, TurnKind

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from datetime import datetime, timedelta

    from pydantic import JsonValue

    from dmw.content.public.process import CapabilityRequirement
    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.capabilities.route_status import RouteRuns
    from dmw.threads.domain.capability_basis import TurnCapabilityBasis
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.turn_entries import TurnRequestedPayload
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.preparation.turn_builder import PreparedTurn, TurnPlan
    from dmw.threads.protocol.capabilities import CapabilityReport, ProfileReport
    from dmw.threads.protocol.turns import AgentSetupKind, TurnRoute
    from dmw.threads.services.turns.runner_parts import LoadedThread


@dataclass(frozen=True, slots=True)
class SessionPolicy:
    token_lifetime: timedelta
    """How long a session's MCP token lives (`token_lifetime_minutes`)."""
    turn_margin: timedelta
    """A continued session's token must outlive the turn by its timeout and this."""


async def choose_session(  # noqa: PLR0913 - keyword-only facts of one choice
    storage: ThreadsStorage,
    view: PathView,
    policy: SessionPolicy,
    *,
    isolated: bool,
    route: TurnRoute,
    skill_servers: tuple[str, ...],
    agent_setup: AgentSetupKind,
    now: datetime,
) -> AgentSessionRequest:
    if isolated:
        return _new(AgentSessionMode.ISOLATED)
    if view.attached_connector is None:
        return _new(AgentSessionMode.FRESH)
    route_document = route.model_dump(mode="json")
    for session in await storage.sessions.active_of_thread(ThreadId.parse(view.thread_id)):
        if (
            not session.isolated
            and session.connector_id == uuid.UUID(view.attached_connector)
            and session.route == route_document
            and session.permission_profile == view.settings.permission_profile
            and tuple(session.skill_servers) == skill_servers
            and session.agent_setup is agent_setup
            and session.token_expires_at - now > policy.turn_margin
        ):
            return AgentSessionRequest(
                mode=AgentSessionMode.CONTINUE, key=str(AgentSessionKey(session.session_key))
            )
    return _new(AgentSessionMode.FRESH)


def _new(mode: AgentSessionMode) -> AgentSessionRequest:
    return AgentSessionRequest(mode=mode, key=str(AgentSessionKey.generate()))


async def ensure_capable(
    stored: StoredReport | None,
    view: PathView,
    request: TurnRequestedPayload,
    requirements: tuple[CapabilityRequirement, ...],
    checker: CapabilityChecker,
) -> TurnCapabilityBasis:
    """`stored`: the attached connector's latest report (`connector_report`)."""
    if view.attached_connector is None:
        raise _mismatch(
            ["attached_connector"], "The host has attached no connector to this Thread yet."
        )
    if stored is None:
        raise _mismatch(["report"], "The host's connector has not reported its agents yet.")
    if request.route.kind == "api_key" and request.tools.skill_servers:
        # Its tool loop offers DMW's MCP tools only (connector.md CN-6): a skill server would be
        # accepted and never reached (Sol audit at 18dcf7e58, item 3).
        raise _mismatch(
            [f"skill_server:{name}" for name in request.tools.skill_servers],
            "An API-key route uses DMW's tools only; this turn's skill servers need an agent "
            "route.",
        )
    report = stored.report
    overrides = await checker.overrides_for(view.bindings.content_version)
    check = checker.check(request.route, report, overrides, requirements, request.agent_setup)
    if not check.capabilities.available:
        # Its agent and PC, so the Thread says which, and how to fix it there, later too (CW-1).
        raise _mismatch(
            [check.capabilities.unavailable_reason or "route"],
            "The host's connector cannot run this route now.",
            agent_id=request.route.agent_id if request.route.kind == "agent" else None,
            connector_id=view.attached_connector,
        )
    profile = next(
        (p for p in report.permission_profiles if p.name == request.permission_profile), None
    )
    if profile is None:
        raise _mismatch(["profile"], "The host's connector has no such permission profile.")
    not_allowed = sorted(set(request.tools.skill_servers) - set(profile.skill_servers))
    if not_allowed:
        raise _mismatch(
            [f"skill_server:{name}" for name in not_allowed],
            "The permission profile does not allow every skill server the turn needs.",
        )
    # An unknown requirement does not block (D17); the basis records it as unknown.
    lacking = [evaluation for evaluation in check.evaluations if evaluation.blocks]
    if lacking:
        raise _mismatch(
            [evaluation.capability for evaluation in lacking],
            "The chosen LLM lacks a capability the step requires.",
        )
    return check.basis(stored.received_at)


async def fallback_runs(
    stored: StoredReport | None, loaded: LoadedThread, plan: TurnPlan, checker: CapabilityChecker
) -> RouteRuns | None:
    """Whether a fallback route can run the planned turn on the host's connector (Q-93): the
    check `ensure_capable` makes, with what the step or a reply declares, before the route
    is chosen. `None` without a report: then no route is known to run."""
    if stored is None:
        return None
    report = stored.report
    overrides = await checker.overrides_for(loaded.view.bindings.content_version)
    step = (
        loaded.outline.step(plan.step_key)
        if plan.turn_kind is TurnKind.STEP and loaded.outline is not None and plan.step_key
        else None
    )
    requirements = (
        step.requirements
        if step is not None and step.requirements is not None
        else reply_requirements(loaded.view.settings.reply_tools.dmw)
    )
    setup = planned_agent_setup(
        loaded.path, loaded.view.settings.agent_setup, plan.talk, plan.agent_setup
    )
    return lambda route: checker.check(route, report, overrides, requirements, setup).runs


async def prepared_on_a_capable_route(
    build: Callable[[RouteRuns], Awaitable[PreparedTurn]],
    stored: StoredReport | None,
    view: PathView,
    runs: RouteRuns | None,
    checker: CapabilityChecker,
) -> tuple[PreparedTurn, TurnCapabilityBasis]:
    """The turn `build` prepares, and its basis (`ensure_capable`). A fallback the prepared
    turn can't run, for its skill servers, its context size or the server's input limit,
    known once it is prepared, gives way to the next (Q-93, R3); the Thread's own route is
    refused as it is.
    Each pass refuses one more fallback, so it ends with the Thread's routes."""
    refused: list[TurnRoute] = []
    while True:
        try:
            prepared = await build(
                lambda route: route not in refused and (runs is None or runs(route))
            )
        except FallbackTooLarge as too_large:
            refused.append(too_large.route)
            continue
        try:
            basis = await ensure_capable(
                stored, view, prepared.payload, prepared.requirements, checker
            )
        except DmwError as error:
            if error.code is not ErrorCode.CAPABILITY_MISMATCH or prepared.fell_back is None:
                raise
            refused.append(prepared.fell_back)
            continue
        return prepared, basis


@dataclass(frozen=True, slots=True)
class StoredReport:
    report: CapabilityReport
    received_at: datetime


async def connector_report(storage: ThreadsStorage, connector: str | None) -> StoredReport | None:
    """The latest report of `connector` (a Thread's attached one, read once per turn, or the
    PC a settings change is checked against), if any."""
    stored = None if connector is None else await storage.reports.find(ConnectorId.parse(connector))
    if stored is None:
        return None
    return StoredReport(report=stored.capability_report(), received_at=stored.received_at)


async def offered_on(storage: ThreadsStorage, connector: str | None) -> CapabilityReport | None:
    """What `connector` last reported its agents and routes offer, which a host's choice is
    checked against before it is written."""
    stored = await connector_report(storage, connector)
    return None if stored is None else stored.report


def _mismatch(
    missing: list[str],
    message: str,
    *,
    agent_id: str | None = None,
    connector_id: str | None = None,
) -> DmwError:
    details: dict[str, JsonValue] = {"missing": list(missing)}
    if agent_id is not None:
        details["agent_id"] = agent_id
    if connector_id is not None:
        details["connector_id"] = connector_id
    return DmwError(ErrorCode.CAPABILITY_MISMATCH, message, details=details)


def opens_workspace_to_tools(profile: ProfileReport | None) -> bool:
    """Whether a permission profile opens the host's workspace to reviewed tools (Q-81)."""
    return profile is not None and profile.item_tools_workspace is not ItemToolsWorkspace.NONE


async def require_workspace_open_to_tools(storage: ThreadsStorage, view: PathView) -> None:
    """A path in the host's workspace is taken only while the Run's permission profile, as the
    host's connector last reported it, opens the workspace to tools (Q-81): else the tool that
    reads it is refused later; a profile the PC no longer lists opens nothing. With no PC or
    report, the turn's own checks decide (`ensure_capable`, the connector's admission)."""
    stored = await connector_report(storage, view.attached_connector)
    if stored is None:
        return
    name = view.settings.permission_profile
    profile = next((p for p in stored.report.permission_profiles if p.name == name), None)
    if opens_workspace_to_tools(profile):
        return
    raise DmwError(
        ErrorCode.CAPABILITY_MISMATCH,
        "The Run's file access on its PC does not open the workspace to tools, so the file "
        "can't be read. Choose a file access that opens it, then send the path again.",
        details={
            "missing": ["item_tools_workspace"],
            "permission_profile": name,
            "connector_id": view.attached_connector,
        },
    )
