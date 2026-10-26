"""Selection within one source (R3-2, capabilities.md CAP-3): statements are selected
before estimates, so an estimate never hides a stated limit. Fictional reports only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.threads import RequirementOutcome
from tests.threads.capabilities.test_capability_resolution import _as_dict, _fact, _needs, _report

if TYPE_CHECKING:
    from pydantic import JsonValue


def test_a_statement_is_selected_before_an_estimate_of_the_same_source() -> None:
    """R3-2: neither a more specific nor a newer estimate hides a stated limit."""
    route_wide = _fact("context_tokens", 64_000, "reported", model_id=None)
    model_estimate: JsonValue = {
        **_as_dict(_fact("context_tokens", 200_000, "reported")),
        "provenance": "estimate",
    }
    older_stated = _fact(
        "context_tokens", 64_000, "reported", observed_at="2026-10-26T00:00:00.000Z"
    )
    newer_estimate: JsonValue = {
        **_as_dict(
            _fact("context_tokens", 200_000, "reported", observed_at="2026-10-26T00:00:01.000Z")
        ),
        "provenance": "estimate",
    }
    for facts in ((route_wide, model_estimate), (older_stated, newer_estimate)):
        evaluation = _needs(_report(*facts), 150_000)
        assert (evaluation.outcome, evaluation.blocks) == (RequirementOutcome.NOT_MET, True)
        basis = evaluation.basis()
        assert (basis.value, basis.hint) == (64_000, None)
