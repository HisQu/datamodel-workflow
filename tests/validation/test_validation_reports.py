"""Unavailable checks block at every report boundary; skipped checks do not."""

from dataclasses import replace
from typing import Literal

import pytest

from datamodel_workflow.datamodel.validation.models import (
    CheckStatus,
    CQResult,
    DatasetCheckReport,
    RegressionResult,
    SectionResult,
)


def _report() -> DatasetCheckReport:
    passed = SectionResult("passed", "checked")
    return DatasetCheckReport(
        "a" * 64, {}, passed, passed, passed, passed, passed, (), passed
    )


@pytest.mark.parametrize("position", ["primary", "regression"])
@pytest.mark.parametrize("part", ["execution", "comparison"])
@pytest.mark.parametrize(
    "status, blocking",
    [("failed", True), ("unavailable", True), ("passed", False), ("skipped", False)],
)
def test_cq_status_blocks_primary_and_regression_reports(
    position: Literal["primary", "regression"],
    part: Literal["execution", "comparison"],
    status: CheckStatus,
    blocking: bool,
) -> None:
    section = SectionResult(status, "recorded outcome")
    passed = SectionResult("passed", "checked")
    cq = CQResult(
        "question",
        section if part == "execution" else passed,
        section if part == "comparison" else passed,
    )
    regression = RegressionResult("accepted-example", passed, (cq,))
    report = replace(
        _report(),
        cqs=(cq,) if position == "primary" else (),
        regressions=(regression,) if position == "regression" else (),
    )
    assert section.blocking is blocking
    assert cq.blocking is blocking
    assert regression.blocking is blocking
    assert report.blocking is blocking
