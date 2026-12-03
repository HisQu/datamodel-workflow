"""Spec: connector.md TA-5b and CN-4, M5 of the 30 Nov plan. An agent on the person's profile
has a login for each setup (agent-profiles.md AP-1), and a turn is admitted by the login it
will use: the report's `status_by_setup` (connector 0.1.16) for the turn's setup. A report
from 0.1.14 or 0.1.15 has no such field, and its one `status` decides every setup, as before.
Pure functions over fictional reports."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.threads import AgentRoute, CapabilityReport, RouteUnavailability
from dmw.threads.capabilities.resolution import route_unavailability
from dmw.threads.capabilities.route_check import CapabilityChecker
from dmw.threads.capabilities.route_status import turn_route_unavailability
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.protocol.turns import AgentSetupKind
from dmw.threads.services.turns.sessions import StoredReport, ensure_capable
from tests.threads.fictional_threads import AGENT_ID, capability_report
from tests.threads.log_builder import CONTENT_VERSION, LogBuilder

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.kernel.capability_vocabulary import CapabilityVocabulary
    from dmw.threads.domain.path_types import PathView

AGENT: Final = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None)
EXTEND: Final = AgentSetupKind.EXTEND
DMW_ONLY: Final = AgentSetupKind.DMW_ONLY


def _report(**agent: JsonValue) -> CapabilityReport:
    report = capability_report()
    agents = report["agents"]
    assert isinstance(agents, list)
    assert isinstance(agents[0], dict)
    return CapabilityReport.model_validate({**report, "agents": [{**agents[0], **agent}]})


def _own_login_signed_out() -> CapabilityReport:
    """0.1.16: the person's own login refused, DMW's own works; `status` is the default's."""
    return _report(
        status="not_logged_in",
        profile_kind="user",
        status_by_setup={"extend": "not_logged_in", "dmw_only": "ready"},
    )


def test_a_report_from_0_1_15_decides_every_setup_from_its_one_status() -> None:
    signed_out = _report(status="not_logged_in")
    ready = _report(status="ready")
    for setup in (EXTEND, DMW_ONLY):
        assert route_unavailability(AGENT, signed_out, setup) is RouteUnavailability.NOT_LOGGED_IN
        assert route_unavailability(AGENT, ready, setup) is None


def test_a_turn_is_admitted_by_the_login_of_its_own_setup() -> None:
    own_refused = _own_login_signed_out()
    assert route_unavailability(AGENT, own_refused, EXTEND) is RouteUnavailability.NOT_LOGGED_IN
    assert route_unavailability(AGENT, own_refused, DMW_ONLY) is None, "DMW's login works"
    assert turn_route_unavailability((AGENT,), own_refused, DMW_ONLY) is None
    dmw_refused = _report(
        status="ready", status_by_setup={"extend": "ready", "dmw_only": "not_logged_in"}
    )
    assert route_unavailability(AGENT, dmw_refused, EXTEND) is None
    assert (
        turn_route_unavailability((AGENT,), dmw_refused, DMW_ONLY)
        is RouteUnavailability.NOT_LOGGED_IN
    )


def test_the_connectors_page_shows_the_default_setups_status() -> None:
    """Without a setup, the agent's own `status`: what the PC's card and the page show."""
    assert route_unavailability(AGENT, _own_login_signed_out()) is RouteUnavailability.NOT_LOGGED_IN


def _checker() -> CapabilityChecker:
    async def no_overrides(_version: object) -> tuple[()]:
        return ()

    content = SimpleNamespace(process_items=SimpleNamespace(capability_overrides=no_overrides))
    return CapabilityChecker(cast("ContentModule", content), cast("CapabilityVocabulary", None), ())


def _request(setup: AgentSetupKind) -> TurnRequestedPayload:
    log = LogBuilder()
    log.message("Annotate the fictional charter of Sonstwo.")
    log.requested(TurnId.generate(), step_key="annotate")
    payload = log.entries[-1].payload
    assert isinstance(payload, TurnRequestedPayload)
    return payload.model_copy(update={"route": AGENT, "agent_setup": setup})


@pytest.mark.asyncio
async def test_dispatch_checks_the_requested_turns_own_setup() -> None:
    stored = StoredReport(
        report=_own_login_signed_out(), received_at=datetime(2026, 12, 3, tzinfo=UTC)
    )
    view = cast(
        "PathView",
        SimpleNamespace(
            attached_connector="fictional-pc",
            bindings=SimpleNamespace(content_version=str(CONTENT_VERSION)),
        ),
    )
    await ensure_capable(stored, view, _request(DMW_ONLY), (), _checker())
    with pytest.raises(DmwError) as refused:
        await ensure_capable(stored, view, _request(EXTEND), (), _checker())
    assert refused.value.code is ErrorCode.CAPABILITY_MISMATCH
    assert refused.value.details["missing"] == ["not_logged_in"]
