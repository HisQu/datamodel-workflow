"""Agent sessions and capabilities at preparation (threads.md T-5, T-4; connector.md CN-4).

A request continues the attached connector's active session for this Thread when route,
permission profile and skill servers are the same and its MCP token outlives the turn;
otherwise it is `fresh`. Isolated steps always get a new session. Before a turn is
requested, the attached connector's latest report must show that the route is ready, the
profile exists and allows the skill servers, and the model has every capability the step
requires (`capability_mismatch` names what is missing).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ConnectorId, ThreadId
from dmw.threads.connector_hub.protocol.turns import AgentSessionMode, AgentSessionRequest
from dmw.threads.preparation.capabilities import missing_capabilities, route_capabilities

if TYPE_CHECKING:
    from datetime import datetime, timedelta

    from pydantic import JsonValue

    from dmw.content import RequiredCapabilities
    from dmw.threads.connector_hub.protocol.turns import TurnRoute
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.domain.turn_entries import TurnRequestedPayload
    from dmw.threads.persistence.storage import ThreadsStorage
    from dmw.threads.preparation.capabilities import CapabilityManifest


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
            and session.token_expires_at - now > policy.turn_margin
        ):
            return AgentSessionRequest(
                mode=AgentSessionMode.CONTINUE, key=str(AgentSessionKey(session.session_key))
            )
    return _new(AgentSessionMode.FRESH)


def _new(mode: AgentSessionMode) -> AgentSessionRequest:
    return AgentSessionRequest(mode=mode, key=str(AgentSessionKey.generate()))


async def ensure_capable(
    storage: ThreadsStorage,
    view: PathView,
    request: TurnRequestedPayload,
    required: RequiredCapabilities,
    manifest: CapabilityManifest,
) -> None:
    if view.attached_connector is None:
        raise _mismatch(
            ["attached_connector"], "The host has attached no connector to this Thread yet."
        )
    stored = await storage.reports.find(ConnectorId.parse(view.attached_connector))
    if stored is None:
        raise _mismatch(["report"], "The host's connector has not reported its agents yet.")
    report = stored.capability_report()
    capabilities = route_capabilities(request.route, report, manifest)
    if not capabilities.available:
        raise _mismatch(
            [capabilities.unavailable_reason or "route"],
            "The host's connector cannot run this route now.",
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
    missing = missing_capabilities(required, capabilities)
    if missing:
        raise _mismatch(
            missing, "The chosen model lacks a capability the step requires, or it is unknown."
        )


def _mismatch(missing: list[str], message: str) -> DmwError:
    details: dict[str, JsonValue] = {"missing": list(missing)}
    return DmwError(ErrorCode.CAPABILITY_MISMATCH, message, details=details)
