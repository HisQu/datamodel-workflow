"""Spec: what a candidate's check report says about accepting it (E3, workflow design
proposal section 9; WI-8.2, WI-8.3). Reasoning comes first and must be there: a report
without the consistency result could not show the candidate consistent, so it reads
`cannot_run`, never a pass. A logical inconsistency and a shapes violation block. A check
that could not run blocks as `cannot_run`. Competency questions never block, and the data
model's own unsatisfiable classes are shown but do not block, as at a merge (R-3)."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CannotRunReason,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    acceptance_gate,
)

_KIND_OF: Final = {
    CONSISTENCY_CHECK_ID: CheckKind.CONSISTENCY,
    UNSATISFIABLE_CLASSES_CHECK_ID: CheckKind.UNSATISFIABLE_CLASSES,
    "shapes": CheckKind.SHAPES,
    "question": CheckKind.COMPETENCY_QUESTION,
    "run": CheckKind.RUN,
}


def _result(check_id: str, status: CheckStatus) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        kind=_KIND_OF[check_id],
        status=status,
        summary=f"Fictional {check_id}: {status}.",
        cannot_run_reason=(
            CannotRunReason.INFERENCE_TOO_LARGE if status is CheckStatus.CANNOT_RUN else None
        ),
        findings=(),
        finding_count=0,
        solution_count=None,
    )


def _report(**statuses: CheckStatus) -> CheckReport:
    return CheckReport(
        engine="fictional",
        asserted_triple_count=3,
        inferred_triple_count=None,
        results=tuple(_result(check_id, status) for check_id, status in statuses.items()),
    )


PASSED: Final = CheckStatus.PASSED
FAILED: Final = CheckStatus.FAILED
CANNOT_RUN: Final = CheckStatus.CANNOT_RUN


@pytest.mark.parametrize(
    ("report", "reads_as"),
    [
        # A shapes-only pass is the hidden pass section 9 forbids.
        (_report(shapes=PASSED), PASSED),
        (_report(), None),
    ],
    ids=["shapes only", "empty"],
)
def test_a_report_without_the_reasoning_cannot_run_and_never_passes(
    report: CheckReport, reads_as: CheckStatus | None
) -> None:
    if reads_as is not None:
        assert report.status is reads_as, "the report alone would read as a pass"

    gate = acceptance_gate(report)

    assert gate.status is CANNOT_RUN
    assert gate.reasoning_missing


@pytest.mark.parametrize(
    ("statuses", "expected", "blocking"),
    [
        pytest.param(
            {"consistency": FAILED, "unsatisfiable_classes": PASSED, "shapes": PASSED},
            FAILED,
            ("consistency",),
            id="an inconsistency blocks even when the shapes pass",
        ),
        pytest.param(
            {"consistency": CANNOT_RUN, "unsatisfiable_classes": CANNOT_RUN, "shapes": PASSED},
            CANNOT_RUN,
            ("consistency",),
            id="reasoning that could not run blocks as cannot run",
        ),
        pytest.param(
            {"consistency": PASSED, "unsatisfiable_classes": PASSED, "shapes": FAILED},
            FAILED,
            ("shapes",),
            id="a shapes violation blocks",
        ),
        pytest.param(
            {"consistency": PASSED, "unsatisfiable_classes": PASSED, "shapes": CANNOT_RUN},
            CANNOT_RUN,
            ("shapes",),
            id="shapes that could not run block as cannot run",
        ),
        pytest.param(
            {"consistency": PASSED, "shapes": FAILED, "run": CANNOT_RUN},
            FAILED,
            ("shapes", "run"),
            id="a failure outranks a check that could not run",
        ),
        pytest.param(
            {
                "consistency": PASSED,
                "unsatisfiable_classes": FAILED,
                "shapes": PASSED,
                "question": FAILED,
            },
            PASSED,
            (),
            id="questions and the data model's unsatisfiable classes never block",
        ),
    ],
)
def test_reasoning_and_shapes_block_acceptance(
    statuses: dict[str, CheckStatus], expected: CheckStatus, blocking: tuple[str, ...]
) -> None:
    gate = acceptance_gate(_report(**statuses))

    assert gate.status is expected
    assert tuple(result.check_id for result in gate.blocking) == blocking
    assert not gate.reasoning_missing
