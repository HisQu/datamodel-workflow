"""Spec: test data that the data model's and the process graph's checks both read has a result in
each report, under one ID (`check_requests.py`). A load runs stopped checks again only where
every result may pass on a second run (checks.md), and its refusal names each reason."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock

import pytest

from dmw.kernel.checks import CannotRunReason
from dmw.seeding import SeedingFailedError, change_set_replay
from dmw.seeding.loader_change_sets import run_stopped_checks_again
from dmw.seeding.review_reads import with_reasons
from tests.seeding.test_replay_conflicts import _findings, _recorded, _review, _state

if TYPE_CHECKING:
    from pydantic import JsonValue

SHARED = "01a00000-0000-7000-8000-0000000000e1@c0ffee0000000000000000000000000000000000"


def _asked(api: Mock) -> list[str]:
    """The methods of the requests the client was asked for."""
    return [call.args[0] for call in api.json.call_args_list]


@pytest.mark.parametrize(
    ("data_model", "process", "runs_again"),
    [
        (CannotRunReason.ENGINE_FAILED, CannotRunReason.TIME_LIMIT_EXCEEDED, True),
        (CannotRunReason.INVALID_INPUT, CannotRunReason.TIME_LIMIT_EXCEEDED, False),
        (CannotRunReason.TIME_LIMIT_EXCEEDED, CannotRunReason.INVALID_INPUT, False),
    ],
)
def test_each_report_of_shared_test_data_counts(
    data_model: CannotRunReason, process: CannotRunReason, *, runs_again: bool
) -> None:
    def results(reason: CannotRunReason) -> list[JsonValue]:
        return [{"check_id": SHARED, "cannot_run_reason": reason.value}]

    checks: JsonValue = {"results": results(data_model), "process": {"results": results(process)}}
    review: JsonValue = {"review": {"checks": checks}}
    api = Mock()

    run_stopped_checks_again(api, "a-change-set", review, blocked=False)

    assert ("POST" in _asked(api)) is runs_again
    [named] = with_reasons(review, (SHARED,))
    assert data_model.value in named
    assert process.value in named


def test_a_failure_under_the_same_id_stops_a_saved_run_without_a_second_run() -> None:
    results: JsonValue = [{"check_id": SHARED, "cannot_run_reason": "time_limit_exceeded"}]
    process: JsonValue = {"results": [{"check_id": SHARED, "cannot_run_reason": None}]}
    open_findings = _findings(0) | {
        "failing_check_ids": [SHARED],
        "not_runnable_check_ids": [SHARED],
    }
    checks: JsonValue = {"results": results, "process": process}
    review = _review() | {"review": {"checks": checks}, "open_findings": open_findings}
    api = Mock()
    api.json.return_value = review

    with pytest.raises(SeedingFailedError, match="fails checks"):
        change_set_replay._merge(  # noqa: SLF001 - the merge rule under test
            api, "replay", _recorded(), _state(0), historical=False
        )

    assert "POST" not in _asked(api)
