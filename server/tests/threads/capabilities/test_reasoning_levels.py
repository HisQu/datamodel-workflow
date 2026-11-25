"""Which reasoning level an agent turn runs with (Johannes, 3 Nov 16:51, "And yes for the
reasoning level pass on"): the Run's own choice, else the person's preferred level for that
agent, else the installation's, each only where the agent offers it, as its PC reported at run
time. "Standard" is a preference the PC may run lower (live 25 Nov: a default "xhigh" the turn's
session lacked failed a Run); a Run's own level is a demand. Pure functions over fictional
reports."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.threads import AgentRoute, ApiKeyRoute, CapabilityReport, PreferredReasoningLevels
from dmw.threads.capabilities.reasoning_levels import unoffered_effort, with_preferred_effort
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


def test_the_runs_own_level_wins_over_both_preferences() -> None:
    chosen = STANDARD.model_copy(update={"reasoning_effort": "low"})
    assert _effort(chosen, _report("low", "medium", "high")) == "low"


def test_standard_takes_the_persons_level_before_the_installations() -> None:
    assert _effort(STANDARD, _report("low", "medium", "high")) == "medium"


def test_a_level_the_agent_does_not_offer_falls_through_to_the_next() -> None:
    assert _effort(STANDARD, _report("high", "xhigh")) == "high"
    assert _effort(STANDARD, _report("low", "xhigh")) is None
    only_installation = PreferredReasoningLevels(installation=MappingProxyType({AGENT_ID: "high"}))
    chosen = with_preferred_effort(STANDARD, _report("high"), only_installation)
    assert isinstance(chosen, AgentRoute)
    assert chosen.preferred_reasoning_efforts == ["high"]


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
    chosen = with_preferred_effort(smuggled, _report(), BOTH)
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


def test_an_agent_that_offers_no_levels_or_no_report_keeps_its_own() -> None:
    assert _effort(STANDARD, _report()) is None
    assert _effort(STANDARD, None) is None


def test_the_offer_is_known_for_the_agents_default_llm_only() -> None:
    """The report lists the levels of the LLM a session starts with; another LLM may offer
    others, and the PC refuses a turn whose level it doesn't offer."""
    report = _report("medium", "high")
    assert _effort(STANDARD.model_copy(update={"model_id": DEFAULT_LLM}), report) == "medium"
    assert _effort(STANDARD.model_copy(update={"model_id": "fake-model-b"}), report) is None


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
