"""Spec: a turn's usage total is known only when every record knows the value; unknown usage is
never 0 (threads.md T-12, Q-50). schema/usage-totals/golden.json holds module C's cases; this
adapter (the server's server keys) and the connector
(connector/test/routes/usageTotalsGolden.test.ts) both reproduce them, so neither side can
change the rule alone."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from dmw.threads.protocol.turns import UsageRecord, UsageTotals
from dmw.threads.server_keys.turn_execution import usage_totals

GOLDEN: Final = Path(__file__).resolve().parents[4] / "schema" / "usage-totals" / "golden.json"
CASES: Final = json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]

# What the totals don't read, the same for every case.
RECORD_TEMPLATE: Final = {
    "route_kind": "api_key",
    "agent_name": None,
    "agent_version": None,
    "provider": "example.invalid",
    "model_id": "fictional-model",
    "source": "provider_reported",
}


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_the_server_keys_total_usage_as_module_cs_golden_cases_say(case: dict[str, object]) -> None:
    records = [
        UsageRecord.model_validate({**RECORD_TEMPLATE, **record})
        for record in case["records"]  # type: ignore[attr-defined]
    ]
    assert usage_totals(records) == UsageTotals.model_validate(case["total"])
