"""Which reasoning level an agent turn runs with (Johannes, 3 Nov 16:51, "And yes for the
reasoning level pass on"): the Run's own choice, else the person's preferred level for that
agent, else the installation's, each only where the agent offers it, as its PC reported at run
time. "Standard" is a preference the PC may run lower (live 25 Nov: a default "xhigh" the turn's
session lacked failed a Run); a Run's own level is a demand. Pure functions over fictional
reports."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

import pytest

from dmw.threads import AgentRoute, ApiKeyRoute, CapabilityReport, PreferredReasoningLevels
from dmw.threads.capabilities.reasoning_levels import (
    standard_reasoning_effort,
    unoffered_effort,
    with_preferred_effort,
)
from dmw.threads.protocol.turns import AgentSessionMode
from tests.threads.fictional_threads import AGENT_ID, capability_report

DEFAULT_LLM: Final = "fake-model-a"
STANDARD: Final = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None)
BOTH: Final = PreferredReasoningLevels(
    personal=MappingProxyType({AGENT_ID: "medium"}),
    installation=MappingProxyType({AGENT_ID: "high"}),
)


def _report(*efforts: str) -> CapabilityReport:
    report = capability_report()
    agents = report["agents"]
    assert isinstance(agents, list)
    agent = agents[0]
    assert isinstance(agent, dict)
    agent["default_model_id"] = DEFAULT_LLM
    agent["reasoning_efforts"] = [
        {"effort_id": effort, "display_name": effort.title()} for effort in efforts
    ]
    return CapabilityReport.model_validate(report)


def _effort(route: AgentRoute | ApiKeyRoute, report: CapabilityReport | None) -> str | None:
    """The level the turn asks for first: the Run's own, else "Standard"'s preferred one."""
    chosen = with_preferred_effort(route, report, BOTH)
    if not isinstance(chosen, AgentRoute):
        return None
    return chosen.reasoning_effort or next(iter(chosen.preferred_reasoning_efforts), None)


@pytest.mark.parametrize(
    ("route", "effort"),
    [
        (STANDARD.model_copy(update={"reasoning_effort": "low"}), "low"),  # the Run's own wins
        (STANDARD, "medium"),  # then the person's, before the installation's
    ],
    ids=["the Run's own level", "standard"],
)
def test_standard_takes_the_persons_level_before_the_installations(
    route: AgentRoute, effort: str
) -> None:
    assert _effort(route, _report("low", "medium", "high")) == effort


def _preference(route: AgentRoute, report: CapabilityReport | None) -> list[str]:
    chosen = with_preferred_effort(route, report, BOTH)
    assert isinstance(chosen, AgentRoute)
    return chosen.preferred_reasoning_efforts


def test_the_report_never_vetoes_a_preferred_level() -> None:
    """The report is a probe session's: a level it lacks goes alone, for the turn's session
    to offer or not (Sol r1 S1); one it lists brings the levels below it."""
    assert _preference(STANDARD, _report("high", "xhigh")) == ["medium"]
    assert _preference(STANDARD, _report("low", "medium", "high")) == ["medium", "low"]


def test_standard_never_asks_for_more_than_the_persons_level() -> None:
    """The installation's level applies only to a person without one: it never comes after
    the person's ladder, where a session lacking theirs would run a higher one (Sol r2 R2-1)."""
    for report in (_report("low", "medium", "high"), _report("high"), None):
        assert "high" not in _preference(STANDARD, report)


def test_standard_asks_for_the_preferred_level_then_the_reported_ones_below_it() -> None:
    """The PC runs the first its session offers: a session that lacks the preferred level
    runs the nearest one below, never a higher one, and the turn is never refused for it."""
    installation = PreferredReasoningLevels(installation=MappingProxyType({AGENT_ID: "high"}))
    chosen = with_preferred_effort(
        STANDARD, _report("low", "medium", "high", "xhigh"), installation
    )
    assert isinstance(chosen, AgentRoute)
    assert chosen.reasoning_effort is None
    assert chosen.preferred_reasoning_efforts == ["high", "medium", "low"]


def test_the_runs_own_level_is_a_demand_without_a_preference() -> None:
    chosen = with_preferred_effort(
        STANDARD.model_copy(update={"reasoning_effort": "low"}), _report("low", "medium"), BOTH
    )
    assert isinstance(chosen, AgentRoute)
    assert chosen.preferred_reasoning_efforts == []


def test_a_preference_is_the_turn_builders_alone() -> None:
    """A route that arrives with levels of its own is asked again: none reported, none sent."""
    smuggled = STANDARD.model_copy(update={"preferred_reasoning_efforts": ["xhigh"]})
    chosen = with_preferred_effort(smuggled, _report(), PreferredReasoningLevels())
    assert isinstance(chosen, AgentRoute)
    assert chosen.preferred_reasoning_efforts == []


def test_a_chosen_level_the_report_lacks_is_refused_with_the_offered_ones() -> None:
    report = _report("medium", "high")
    refused = unoffered_effort(STANDARD.model_copy(update={"reasoning_effort": "xhigh"}), report)
    assert [effort.effort_id for effort in refused or ()] == ["medium", "high"]
    assert (
        unoffered_effort(STANDARD.model_copy(update={"reasoning_effort": "high"}), report) is None
    )
    assert unoffered_effort(STANDARD, report) is None


def test_a_chosen_level_whose_offer_is_unknown_is_left_to_the_pc() -> None:
    """No report, or an LLM other than the default: the report lists no levels for it."""
    chosen = STANDARD.model_copy(update={"reasoning_effort": "xhigh"})
    assert unoffered_effort(chosen, None) is None
    other_llm = chosen.model_copy(update={"model_id": "fake-model-b"})
    assert unoffered_effort(other_llm, _report("medium")) is None


def test_without_reported_levels_the_preferred_ones_go_alone() -> None:
    """No report, an agent that lists none, or an LLM other than the default (whose levels
    the report does not list): the preferred levels go, for the PC to run where offered."""
    assert _preference(STANDARD, _report()) == ["medium"]
    assert _preference(STANDARD, None) == ["medium"]
    other_llm = STANDARD.model_copy(update={"model_id": "fake-model-b"})
    assert _preference(other_llm, _report("low", "medium", "high")) == ["medium"]
    default_llm = STANDARD.model_copy(update={"model_id": DEFAULT_LLM})
    assert _preference(default_llm, _report("low", "medium")) == ["medium", "low"]


def test_the_picker_shows_the_first_preferred_level_the_report_lists() -> None:
    assert standard_reasoning_effort(STANDARD, _report("low", "medium"), BOTH) == "medium"
    assert standard_reasoning_effort(STANDARD, _report("high"), BOTH) is None


def test_a_resumed_session_keeps_its_own_level() -> None:
    """A talk may resume an isolated step's session, which runs the LLM that step ran, not
    necessarily the agent's default (talk_turns `_resumable`): its levels are unknown (Sol r1
    B2). A fresh, isolated or continued session takes the preferred level."""
    report = _report("medium", "high")
    resumed = with_preferred_effort(STANDARD, report, BOTH, session=AgentSessionMode.RESUME)
    assert resumed == STANDARD
    for mode in (AgentSessionMode.FRESH, AgentSessionMode.ISOLATED, AgentSessionMode.CONTINUE):
        chosen = with_preferred_effort(STANDARD, report, BOTH, session=mode)
        assert isinstance(chosen, AgentRoute)
        assert chosen.preferred_reasoning_efforts[0] == "medium"


def test_an_api_key_route_has_no_reasoning_level() -> None:
    route = ApiKeyRoute(kind="api_key", route_id="openai", model_id="fictional-chat-a")
    assert with_preferred_effort(route, _report("medium"), BOTH) == route
