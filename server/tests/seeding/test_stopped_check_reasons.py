"""Spec: test data that the data model's and the process graph's checks both read has a result in
each report, under one ID (`check_requests.py`). A load runs stopped checks again only where
every result may pass on a second run (checks.md), and its refusal names each reason."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.checks import CannotRunReason
from dmw.seeding import DmwApiClient, HttpRequest, HttpResponse
from dmw.seeding.loader_change_sets import run_stopped_checks_again
from dmw.seeding.review_reads import with_reasons

if TYPE_CHECKING:
    from pydantic import JsonValue

SHARED = "01a00000-0000-7000-8000-0000000000e1@c0ffee0000000000000000000000000000000000"


class Requests:
    """A transport that keeps the methods asked for and answers each with an empty object."""

    def __init__(self) -> None:
        self.methods: list[str] = []

    def send(self, request: HttpRequest) -> HttpResponse:
        self.methods.append(request.method)
        return HttpResponse(status=200, body=b"{}")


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
    asked = Requests()

    run_stopped_checks_again(DmwApiClient(asked), "a-change-set", review, [SHARED])

    assert ("POST" in asked.methods) is runs_again
    [named] = with_reasons(review, [SHARED])
    assert data_model.value in named
    assert process.value in named
