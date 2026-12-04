"""Route status and fallback (Q-93, ADR-0020): a turn skips a route whose key was refused
or whose credit is used up, and runs on the next route the Thread allows; a turn whose
credit runs out mid-way names that next route. Pure functions over fictional reports."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import TurnId
from dmw.threads import AgentRoute, ApiKeyRoute, CapabilityReport, RouteUnavailability
from dmw.threads.capabilities.resolution import route_unavailability
from dmw.threads.capabilities.route_status import (
    blocking_state,
    choose_route,
    route_label,
    turn_route_unavailability,
)
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.preparation.turn_builder import FallbackTooLarge, PreparedTurn
from dmw.threads.protocol.turns import AgentSetupKind
from dmw.threads.protocol.values import Problem
from dmw.threads.services.turns.sessions import StoredReport, prepared_on_a_capable_route
from dmw.threads.services.turns.turn_results import recorded_problem
from tests.threads.fictional_threads import AGENT_ID, NO_SCREENING, capability_report
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.threads.capabilities.route_check import CapabilityChecker
    from dmw.threads.capabilities.route_status import RouteRuns
    from dmw.threads.domain.path_types import PathView
    from dmw.threads.protocol.turns import TurnRoute

OPENAI: Final = ApiKeyRoute(kind="api_key", route_id="openai", model_id="fictional-chat-a")
KISSKI: Final = ApiKeyRoute(kind="api_key", route_id="kisski", model_id="fictional-open-70b")
AGENT: Final = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None)
EXTEND: Final = AgentSetupKind.EXTEND


def _report(**states: str | None) -> CapabilityReport:
    def api_route(route_id: str, state: str | None) -> JsonValue:
        return {
            "route_id": route_id,
            "status": "ready",
            "problem": None,
            "base_url_host": f"{route_id}.example.invalid",
            "key_present": True,
            "models": [
                {"model_id": route.model_id, "display_name": route.model_id}
                for route in (OPENAI, KISSKI)
            ],
            "models_source": "provider_list",
            "models_observed_at": None,
            "api": "openai",
            "provider_status": (
                None
                if state is None
                else {
                    "state": state,
                    "observed_at": "2026-10-20T09:00:00.000Z",
                    "retry_after_seconds": None,
                }
            ),
        }

    routes = [api_route(route_id, state) for route_id, state in states.items()]
    return CapabilityReport.model_validate({**capability_report(), "api_routes": routes})


def test_a_route_out_of_credit_or_with_a_refused_key_is_skipped_for_the_next() -> None:
    report = _report(openai="insufficient_credits", kisski="ok")
    choice = choose_route((OPENAI, KISSKI, AGENT), report)
    assert choice.route == KISSKI
    assert choice.next_route == AGENT
    assert blocking_state(OPENAI, _report(openai="invalid_key")) is not None


def test_a_rate_limit_an_outage_or_no_status_yet_does_not_block() -> None:
    for state in ("rate_limited", "unavailable", None):
        assert choose_route((OPENAI, KISSKI), _report(openai=state)).route == OPENAI
    assert choose_route((OPENAI,), None).route == OPENAI


def test_every_allowed_route_blocked_or_none_chosen_is_a_capability_mismatch() -> None:
    report = _report(openai="insufficient_credits", kisski="invalid_key")
    with pytest.raises(DmwError) as raised:
        choose_route((OPENAI, KISSKI), report)
    assert raised.value.code is ErrorCode.CAPABILITY_MISMATCH
    assert raised.value.details["blocked"] == [
        "API route openai (fictional-chat-a): insufficient_credits",
        "API route kisski (fictional-open-70b): invalid_key",
    ]
    with pytest.raises(DmwError):
        choose_route((), report)


def _with_agent(**changes: JsonValue) -> CapabilityReport:
    report = capability_report()
    agents = report["agents"]
    assert isinstance(agents, list)
    assert isinstance(agents[0], dict)
    return CapabilityReport.model_validate({**report, "agents": [{**agents[0], **changes}]})


def test_a_threads_replies_cannot_run_for_the_reason_preparation_and_dispatch_give() -> None:
    """CP-11, Q-93, SOT-06a: what a Thread's facts say of its replies' route. A refused key
    or spent credit blocks a route unless a fallback runs; an agent that lists no models is
    not refused an explicit one, and one that lists models is refused one it doesn't list."""
    refused = _report(openai="invalid_key", kisski="ok")
    for blocked in (refused, _report(openai="insufficient_credits")):
        assert turn_route_unavailability((OPENAI,), blocked, EXTEND) is RouteUnavailability.BLOCKED
    assert turn_route_unavailability((OPENAI, KISSKI), refused, EXTEND) is None, "its fallback runs"
    signed_out = _with_agent(status="not_logged_in")
    assert (
        turn_route_unavailability((AGENT,), signed_out, EXTEND) is RouteUnavailability.NOT_LOGGED_IN
    )
    explicit = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id="fictional-unlisted")
    assert turn_route_unavailability((explicit,), _with_agent(models=[]), EXTEND) is None
    unlisted = turn_route_unavailability((explicit,), _with_agent(), EXTEND)
    assert unlisted is RouteUnavailability.MODEL_UNAVAILABLE
    assert turn_route_unavailability((), refused, EXTEND) is None, (
        "no route: the composer asks for one"
    )


def _signed_out_agent(report: CapabilityReport) -> CapabilityReport:
    agents = [agent.model_copy(update={"status": "not_logged_in"}) for agent in report.agents]
    return report.model_copy(update={"agents": agents})


def test_a_fallback_skips_an_allowed_route_that_cannot_run_the_turn() -> None:
    """Q-93, FR-CONN-6: a turn whose route is out of credit falls back to the first later
    route that can run it, not merely the first without a provider block; the route it
    would name next is one that can run it too."""
    report = _signed_out_agent(_report(openai="insufficient_credits", kisski="ok"))

    def ready(route: ApiKeyRoute | AgentRoute) -> bool:
        return route_unavailability(route, report, EXTEND) is None

    choice = choose_route((OPENAI, AGENT, KISSKI), report, ready)
    assert choice.route == KISSKI
    assert choice.next_route is None
    lacking = choose_route((OPENAI, KISSKI, AGENT), report, lambda route: route != KISSKI)
    assert lacking.route == AGENT, "a route known to lack a capability is skipped as well"
    assert turn_route_unavailability((OPENAI, AGENT, KISSKI), report, EXTEND) is None


def test_no_runnable_fallback_refuses_before_the_turn_and_names_each_route() -> None:
    report = _signed_out_agent(_report(openai="invalid_key"))
    with pytest.raises(DmwError) as raised:
        choose_route(
            (OPENAI, AGENT),
            report,
            lambda route: route_unavailability(route, report, EXTEND) is None,
        )
    assert raised.value.code is ErrorCode.CAPABILITY_MISMATCH
    assert raised.value.details["blocked"] == ["API route openai (fictional-chat-a): invalid_key"]
    assert raised.value.details["cannot_run"] == [f"agent {AGENT_ID}"]


def test_a_signed_out_own_route_is_no_reason_to_fall_back() -> None:
    """Q-93's trigger is the provider's status: the Thread's own agent, signed out, stays its
    route, and preparation refuses it with the reason, though a fallback could run."""
    report = _signed_out_agent(_report(kisski="ok"))
    choice = choose_route((AGENT, KISSKI), report, lambda route: route != AGENT)
    assert choice.route == AGENT
    assert (
        turn_route_unavailability((AGENT, KISSKI), report, EXTEND)
        is RouteUnavailability.NOT_LOGGED_IN
    )


def _credits_problem() -> Problem:
    return Problem.model_validate(
        {
            "type": "urn:dmw:error:provider_insufficient_credits",
            "title": "Provider credit exhausted",
            "status": 402,
            "detail": "The provider reports that the route's credit or quota is used up.",
            "instance": "urn:dmw:connector-message:0192f0d0-0000-7000-8000-000000000001",
            "code": "provider_insufficient_credits",
            "request_id": "0192f0d0-0000-7000-8000-000000000001",
            "details": {"retry_after_seconds": None},
        }
    )


def test_a_turn_out_of_credit_names_the_next_allowed_route() -> None:
    recorded = recorded_problem(_credits_problem(), KISSKI, NO_SCREENING)
    assert recorded.code == "provider_insufficient_credits"
    assert recorded.details["next_route"] == KISSKI.model_dump(mode="json")
    assert recorded.detail.endswith("is API route kisski (fictional-open-70b).")

    alone = recorded_problem(_credits_problem(), None, NO_SCREENING)
    assert alone.details["next_route"] is None
    assert "no other route" in alone.detail


def test_a_refused_key_also_names_the_next_route_and_other_problems_do_not() -> None:
    refused = _credits_problem().model_copy(update={"code": "provider_authentication_failed"})
    assert recorded_problem(refused, KISSKI, NO_SCREENING).details[
        "next_route"
    ] == KISSKI.model_dump(mode="json")
    other = _credits_problem().model_copy(update={"code": "provider_request_failed"})
    assert "next_route" not in recorded_problem(other, KISSKI, NO_SCREENING).details


@pytest.mark.asyncio
async def test_a_fallback_the_prepared_turn_cant_run_gives_way_to_the_next() -> None:
    """Q-93, R3 on 749184879: whether a fallback runs a turn shows only once the turn is
    prepared on it (its skill servers, its context size). One that can't gives way to the
    next; with none left, the turn is refused as having no route it allows that can run it."""
    report = _report(openai="insufficient_credits", kisski="ok")
    kisski_chat = KISSKI.model_copy(update={"model_id": "fictional-chat-a"})
    stored = StoredReport(report=report, received_at=datetime(2026, 11, 26, tzinfo=UTC))
    view = cast("PathView", SimpleNamespace(attached_connector="fictional-pc"))
    prepared_on: list[str] = []

    async def build(runs: RouteRuns) -> PreparedTurn:
        choice = choose_route((OPENAI, KISSKI, kisski_chat), report, runs)
        prepared_on.append(route_label(choice.route))
        request = _turn_naming_a_skill_server(choice.route)
        return PreparedTurn(payload=request, requirements=(), fell_back=choice.route)

    with pytest.raises(DmwError) as refused:
        await prepared_on_a_capable_route(
            build, stored, view, None, cast("CapabilityChecker", None)
        )

    assert prepared_on == [route_label(KISSKI), route_label(kisski_chat)]
    assert refused.value.code is ErrorCode.CAPABILITY_MISMATCH
    assert refused.value.details["missing"] == ["route"]


@pytest.mark.asyncio
async def test_a_fallback_whose_turn_is_too_large_to_send_gives_way_to_the_next() -> None:
    """Sol on cf7213c86: a turn prepared on a fallback can exceed the server's input limit
    (a fresh session sends the whole history) where the next would not; it is tried next."""
    report = _report(openai="insufficient_credits", kisski="ok")
    kisski_chat = KISSKI.model_copy(update={"model_id": "fictional-chat-a"})
    stored = StoredReport(report=report, received_at=datetime(2026, 11, 26, tzinfo=UTC))
    view = cast("PathView", SimpleNamespace(attached_connector="fictional-pc"))
    prepared_on: list[str] = []

    async def build(runs: RouteRuns) -> PreparedTurn:
        choice = choose_route((OPENAI, KISSKI, kisski_chat), report, runs)
        prepared_on.append(route_label(choice.route))
        raise FallbackTooLarge(choice.route)

    with pytest.raises(DmwError) as refused:
        await prepared_on_a_capable_route(
            build, stored, view, None, cast("CapabilityChecker", None)
        )

    assert prepared_on == [route_label(KISSKI), route_label(kisski_chat)]
    assert refused.value.details["missing"] == ["route"]


def _turn_naming_a_skill_server(route: TurnRoute) -> TurnRequestedPayload:
    log = LogBuilder()
    log.message("Annotate the fictional charter of Sonstwo.")
    log.requested(TurnId.generate(), step_key="annotate")
    payload = log.entries[-1].payload
    assert isinstance(payload, TurnRequestedPayload)
    tools = payload.tools.model_copy(update={"skill_servers": ["fictional-notes"]})
    return payload.model_copy(update={"tools": tools, "route": route})
