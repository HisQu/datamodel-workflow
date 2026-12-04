"""Capability resolution and matching (capabilities.md CAP-3, CAP-4, CAP-5): sources in
order, facts scoped to the reporting route, overrides by specificity, unknown as missing.
Pure functions over fictional reports; no database."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import (
    AtLeastRequirement,
    CapabilityOverridesContent,
    EqualsRequirement,
)
from dmw.kernel.config import shipped_capability_vocabulary
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads import (
    AgentRoute,
    ApiKeyRoute,
    CapabilityReport,
    CapabilitySource,
    RequirementOutcome,
    RouteUnavailability,
)
from dmw.threads.capabilities.matching import RequirementEvaluation, evaluate_requirements
from dmw.threads.capabilities.overrides import load_installation_rules, project_rules
from dmw.threads.capabilities.resolution import api_route_unavailability, route_capabilities
from dmw.threads.protocol.capabilities import (
    FactProvenance,
    ProviderRouteState,
    ProviderRouteStatus,
)
from tests.threads.fictional_threads import AGENT_ID, capability_report

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

VOCABULARY: Final = shipped_capability_vocabulary()
OVERRIDE_ITEM: Final = "0192f0d0-0000-7000-8000-00000000c0de@" + "a" * 40
MODEL: Final = "fictional-open-70b"


def _fact(
    key: str,
    value: JsonValue,
    source: str,
    *,
    route_id: str = "kisski",
    model_id: str | None = MODEL,
    observed_at: str = "2026-10-19T11:00:00.000Z",
) -> JsonValue:
    return {
        "subject": {"route_kind": "api_key", "route_id": route_id, "model_id": model_id},
        "key": key,
        "value": value,
        "source": source,
        "observed_at": observed_at,
        "evidence": f"fictional {source}",
    }


def _report(*facts: JsonValue, key_present: bool = True) -> CapabilityReport:
    report = capability_report()
    api_route = {
        "route_id": "kisski",
        "status": "ready",
        "problem": None,
        "base_url_host": "chat-ai.example.invalid",
        "key_present": key_present,
        "models": [{"model_id": MODEL, "display_name": MODEL}],
        "models_source": "provider_list",
        "models_observed_at": "2026-10-19T11:00:00.000Z",
        "api": "openai_compatible",
    }
    return CapabilityReport.model_validate(
        {**report, "api_routes": [api_route], "facts": list(facts)}
    )


def _overrides(*entries: dict[str, JsonValue]) -> CapabilityOverridesContent:
    return CapabilityOverridesContent.model_validate(
        {
            "kind": "capability_overrides",
            "name": "Team view",
            "description": "",
            "entries": list(entries),
        }
    )


def _entry(
    key: str, value: JsonValue, *, route_match: str = "chat-ai.*", model_match: str = "*"
) -> dict[str, JsonValue]:
    return {
        "route_kind": "api_key",
        "route_match": route_match,
        "model_match": model_match,
        "key": key,
        "value": value,
        "note": "fictional",
    }


ROUTE: Final = ApiKeyRoute(kind="api_key", route_id="kisski", model_id=MODEL)


def test_each_key_resolves_from_the_first_source_that_says_something() -> None:
    report = _report(
        _fact("tools", value=False, source="observed"),
        _fact("tools", value=True, source="probed"),
        _fact("context_tokens", 128_000, "override_host", model_id=None),
        _fact("usage_reported", value=True, source="observed"),
    )
    resolved = route_capabilities(ROUTE, report, ())
    tools = resolved.resolved("tools")
    assert tools is not None
    assert tools.decided is not None
    assert (tools.value, tools.decided.source) == (True, CapabilitySource.PROBED)
    assert [claim.source for claim in tools.disagreeing] == [CapabilitySource.OBSERVED]
    context = resolved.resolved("context_tokens")
    assert context is not None
    assert context.value == 128_000, "a route fact speaks for its models"
    assert resolved.resolved("text") is None, "nothing says it: unknown"

    rules = project_rules(OVERRIDE_ITEM, _overrides(_entry("tools", value=False)))
    overridden = route_capabilities(ROUTE, report, rules).resolved("tools")
    assert overridden is not None
    assert overridden.decided is not None
    assert overridden.decided.source is CapabilitySource.OVERRIDE_PROJECT
    assert overridden.decided.override == OVERRIDE_ITEM
    assert overridden.value is False
    assert {claim.source for claim in overridden.disagreeing} == {CapabilitySource.PROBED}


def test_facts_belong_to_the_route_and_model_that_reported_them() -> None:
    report = _report(
        _fact("tools", value=True, source="reported", route_id="other-route"),
        _fact("tools", value=True, source="reported", model_id="another-model"),
        _fact("reasoning", value=False, source="reported", model_id=None),
        _fact("reasoning", value=True, source="reported"),
    )
    resolved = route_capabilities(ROUTE, report, ())
    assert resolved.resolved("tools") is None
    reasoning = resolved.resolved("reasoning")
    assert reasoning is not None
    assert reasoning.value is True, "the model's own fact before the route's, in one source"


def test_an_agents_default_model_has_route_facts_and_star_overrides_only() -> None:
    report = CapabilityReport.model_validate(capability_report())
    default_model = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id=None)
    rules = project_rules(
        OVERRIDE_ITEM,
        _overrides(
            {
                **_entry("reasoning", value=True, model_match="fake-model-*"),
                "route_kind": "agent",
                "route_match": "fake-agent",
            },
            {**_entry("native_skills", value=True), "route_kind": "agent", "route_match": "fake-*"},
        ),
    )
    resolved = route_capabilities(default_model, report, rules)
    assert resolved.route_identity == "fake-agent", "overrides match the agent's own name"
    assert resolved.resolved("reasoning") is None
    native = resolved.resolved("native_skills")
    assert native is not None
    assert native.value is True
    chosen = route_capabilities(
        AgentRoute(kind="agent", agent_id=AGENT_ID, model_id="fake-model-a"), report, rules
    )
    assert chosen.resolved("reasoning") is not None


def test_the_more_specific_override_decides_and_equal_ones_that_disagree_leave_it_unknown() -> None:
    rules = (
        *project_rules(OVERRIDE_ITEM, _overrides(_entry("tools", value=False))),
        *project_rules(OVERRIDE_ITEM, _overrides(_entry("tools", value=True, model_match=MODEL))),
    )
    tools = route_capabilities(ROUTE, _report(), rules).resolved("tools")
    assert tools is not None
    assert tools.value is True
    conflicting = (
        *project_rules(OVERRIDE_ITEM, _overrides(_entry("tools", value=False))),
        *project_rules(OVERRIDE_ITEM, _overrides(_entry("tools", value=True))),
    )
    conflicted = route_capabilities(
        ROUTE, _report(_fact("tools", value=True, source="probed")), conflicting
    ).resolved("tools")
    assert conflicted is not None
    assert conflicted.decided is None
    assert conflicted.value is None


def test_requirements_are_met_lacking_or_unknown_and_only_lacking_blocks() -> None:
    report = _report(
        _fact("text", value=True, source="reported"),
        _fact("tools", value=True, source="observed"),
        _fact("reasoning", value=False, source="reported"),
        _fact("context_tokens", 100_000, "reported"),
    )
    requirements = (
        EqualsRequirement(capability="text", equals=True),
        EqualsRequirement(capability="reasoning", equals=True),
        EqualsRequirement(capability="image_input", equals=True),
        AtLeastRequirement(capability="context_tokens", at_least=200_000),
        EqualsRequirement(capability="skills", equals=True),
    )
    evaluations = evaluate_requirements(
        requirements, route_capabilities(ROUTE, report, ()), VOCABULARY
    )
    assert [(evaluation.capability, evaluation.outcome) for evaluation in evaluations] == [
        ("text", RequirementOutcome.MET),
        ("reasoning", RequirementOutcome.NOT_MET),
        ("image_input", RequirementOutcome.UNKNOWN),
        ("context_tokens", RequirementOutcome.NOT_MET),
        ("skills", RequirementOutcome.MET),
    ]
    skills = evaluations[-1].basis()
    assert (skills.matched_key, skills.source, skills.evidence) == (
        "tools",
        CapabilitySource.OBSERVED,
        "fictional observed",
    )
    unknown = evaluations[2].basis()
    assert (unknown.value, unknown.source, unknown.matched_key) == (None, None, None)
    # D17: an unknown requirement warns; only a known shortfall blocks.
    assert [evaluation.capability for evaluation in evaluations if evaluation.blocks] == [
        "reasoning",
        "context_tokens",
    ]


def test_an_estimate_never_meets_or_blocks_and_is_shown_as_the_hint() -> None:
    """R2-1, D17: a size an agent passed on without saying it is the provider's."""
    fact = _fact("context_tokens", 128_000, "observed")
    assert isinstance(fact, dict)
    estimate: JsonValue = {**fact, "provenance": "estimate"}
    routed = ApiKeyRoute(kind="api_key", route_id="kisski", model_id=MODEL)
    for at_least in (150_000, 100_000):
        (evaluation,) = evaluate_requirements(
            [AtLeastRequirement(capability="context_tokens", at_least=at_least)],
            route_capabilities(routed, _report(estimate), ()),
            VOCABULARY,
        )
        assert evaluation.outcome is RequirementOutcome.UNKNOWN, at_least
        assert not evaluation.blocks
        basis = evaluation.basis()
        assert basis.value is None
        assert basis.hint is not None
        assert (basis.hint.value, basis.hint.source) == (128_000, CapabilitySource.OBSERVED)

    stated = route_capabilities(
        routed, _report(estimate, _fact("context_tokens", 64_000, "reported")), ()
    )
    (decided,) = evaluate_requirements(
        [AtLeastRequirement(capability="context_tokens", at_least=100_000)], stated, VOCABULARY
    )
    assert (decided.outcome, decided.blocks) == (RequirementOutcome.NOT_MET, True)
    assert decided.basis().hint is None


def _needs(
    report: CapabilityReport, at_least: int, route: AgentRoute | ApiKeyRoute | None = None
) -> RequirementEvaluation:
    routed = route or ApiKeyRoute(kind="api_key", route_id="kisski", model_id=MODEL)
    (evaluation,) = evaluate_requirements(
        [AtLeastRequirement(capability="context_tokens", at_least=at_least)],
        route_capabilities(routed, report, ()),
        VOCABULARY,
    )
    return evaluation


def test_an_older_connectors_unmarked_observed_window_is_an_estimate() -> None:
    """R3-1: the wire shape of the connector before provenance (52dab1b6), incoming or
    stored. Only an observed context window becomes an estimate; other facts stay stated."""
    legacy: JsonValue = {
        "subject": {"route_kind": "agent", "route_id": AGENT_ID, "model_id": "fake-model-a"},
        "key": "context_tokens",
        "value": 128_000,
        "source": "observed",
        "observed_at": "2026-10-26T09:00:00.000Z",
        "evidence": "acp usage_update: size, the largest seen in completed turns",
    }
    unmarked_flag: JsonValue = {**_as_dict(legacy), "key": "tools", "value": True}
    unmarked_report: JsonValue = {**_as_dict(legacy), "source": "reported", "value": 64_000}
    report = CapabilityReport.model_validate(
        {**capability_report(), "facts": [legacy, unmarked_flag]}
    )
    stored = CapabilityReport.model_validate(report.model_dump(mode="json"))
    route = AgentRoute(kind="agent", agent_id=AGENT_ID, model_id="fake-model-a")
    for loaded in (report, stored):
        assert [fact.provenance for fact in loaded.facts] == [
            FactProvenance.ESTIMATE,
            FactProvenance.STATED,
        ]
        for at_least in (150_000, 100_000):
            evaluation = _needs(loaded, at_least, route)
            assert (evaluation.outcome, evaluation.blocks) == (RequirementOutcome.UNKNOWN, False)
            hint = evaluation.basis().hint
            assert hint is not None
            assert hint.value == 128_000
    reported = CapabilityReport.model_validate({**capability_report(), "facts": [unmarked_report]})
    assert reported.facts[0].provenance is FactProvenance.STATED


def test_an_older_connectors_unmarked_api_route_window_stays_stated() -> None:
    """R4-1: an older connector sent GTA's provider-stated overflow window as an unmarked
    API-key `observed` `context_tokens`; it still decides, incoming and stored."""
    gta_window = {
        **_as_dict(_fact("context_tokens", 64_000, "observed")),
        "evidence": "gta: context_window_tokens",
    }
    report = _report(gta_window)
    stored = CapabilityReport.model_validate(report.model_dump(mode="json"))
    for loaded in (report, stored):
        assert loaded.facts[0].provenance is FactProvenance.STATED
        evaluation = _needs(loaded, 150_000)
        assert (evaluation.outcome, evaluation.blocks) == (RequirementOutcome.NOT_MET, True)
        assert evaluation.basis().value == 64_000


def _as_dict(value: JsonValue) -> dict[str, JsonValue]:
    assert isinstance(value, dict)
    return value


def test_a_route_without_its_key_or_model_or_with_a_refused_key_is_unavailable() -> None:
    """CP-11: one answer, with its reason, for route options, dispatch and the listing."""
    assert (
        route_capabilities(ROUTE, _report(key_present=False), ()).unavailable_reason
        is RouteUnavailability.NO_KEY
    )
    elsewhere = ApiKeyRoute(kind="api_key", route_id="kisski", model_id="not-listed")
    assert (
        route_capabilities(elsewhere, _report(), ()).unavailable_reason
        is RouteUnavailability.MODEL_UNAVAILABLE
    )
    refused = _report()
    (api_route,) = refused.api_routes
    blocked = refused.model_copy(
        update={
            "api_routes": [
                api_route.model_copy(
                    update={
                        "provider_status": ProviderRouteStatus(
                            state=ProviderRouteState.INVALID_KEY,
                            observed_at="2026-10-19T11:00:00.000Z",
                            retry_after_seconds=None,
                        )
                    }
                )
            ]
        }
    )
    assert api_route_unavailability(blocked.api_routes[0]) is RouteUnavailability.BLOCKED
    assert route_capabilities(ROUTE, blocked, ()).unavailable_reason is RouteUnavailability.BLOCKED


def test_the_installation_file_holds_overrides_in_the_items_shape(tmp_path: Path) -> None:
    configured = tmp_path / "capability-overrides.toml"
    configured.write_text(
        '[[overrides]]\nroute_kind = "api_key"\nroute_match = "chat-ai.*"\nmodel_match = "*"\n'
        'key = "tools"\nvalue = true\nnote = "Checked by the operator."\n',
        encoding="utf-8",
    )
    rules = load_installation_rules(configured.as_posix(), VOCABULARY)
    tools = route_capabilities(ROUTE, _report(), rules).resolved("tools")
    assert tools is not None
    assert tools.decided is not None
    assert tools.decided.source is CapabilitySource.OVERRIDE_INSTALLATION
    assert load_installation_rules("", VOCABULARY) == ()

    configured.write_text(
        configured.read_text(encoding="utf-8").replace('"tools"', '"telepathy"'), encoding="utf-8"
    )
    with pytest.raises(DmwError) as invalid:
        load_installation_rules(configured.as_posix(), VOCABULARY)
    assert invalid.value.code is ErrorCode.CONFIGURATION_INVALID


def test_an_override_item_asserts_one_value_per_claim() -> None:
    with pytest.raises(ValueError, match="two values"):
        _overrides(_entry("tools", value=True), _entry("tools", value=False))
