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
from dmw.threads.protocol.turns import AgentSessionMode, AgentSessionRequest

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from pydantic import JsonValue

    from dmw.content.public.process import CapabilityRequirement
    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.domain.capability_basis import TurnCapabilityBasis
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.turn_entries import TurnRequestedPayload
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.protocol.capabilities import CapabilityReport
    from dmw.threads.protocol.turns import AgentSetupKind, TurnRoute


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
    """`stored`: the attached connector's latest report (`stored_report`)."""
    if view.attached_connector is None:
        raise _mismatch(
            ["attached_connector"], "The host has attached no connector to this Thread yet."
        )
    if stored is None:
        raise _mismatch(["report"], "The host's connector has not reported its agents yet.")
    report = stored.report
    overrides = await checker.overrides_for(view.bindings.content_version)
    check = checker.check(request.route, report, overrides, requirements)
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


@dataclass(frozen=True, slots=True)
class StoredReport:
    report: CapabilityReport
    received_at: datetime


async def connector_report(
    storage: ThreadsStorage, connector: str | None
) -> CapabilityReport | None:
    """The latest report of `connector`, if any: what a settings change is checked against."""
    stored = None if connector is None else await storage.reports.find(ConnectorId.parse(connector))
    return None if stored is None else stored.capability_report()


async def stored_report(storage: ThreadsStorage, view: PathView) -> StoredReport | None:
    """The latest report of the Thread's attached connector, if any, read once per turn."""
    if view.attached_connector is None:
        return None
    stored = await storage.reports.find(ConnectorId.parse(view.attached_connector))
    if stored is None:
        return None
    return StoredReport(report=stored.capability_report(), received_at=stored.received_at)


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
