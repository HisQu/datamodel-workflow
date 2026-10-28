"""Test data (X-05): data checked on its own with the model, whose shapes must report exactly
what it expects. Data that must conform expects nothing; data that must fail names each
violation by its focus node and constraint, so a shape that stops firing fails the check.

Every shapes check of the request runs on the test data's own graphs, each with its own
inference; only violations count, as in a shapes check.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from dmw.data.checks.outcomes import finished_result, plural
from dmw.data.checks.shapes import shapes_findings
from dmw.kernel.checks import (
    CheckFinding,
    CheckKind,
    FindingSeverity,
    ShapeViolation,
)

if TYPE_CHECKING:
    from dmw.data.checks.check_graphs import CheckGraphs
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.data.checks.shacl.validators import ShaclValidator
    from dmw.kernel.checks import CheckResult, ShapesCheck, TestDataCheck


def run_test_data_check(
    check: TestDataCheck,
    graphs: CheckGraphs,
    *,
    shapes_checks: tuple[ShapesCheck, ...],
    limits: CheckLimits,
    validator: ShaclValidator,
) -> CheckResult:
    """`graphs` hold the model and this test data only."""
    reported = [
        finding
        for shapes_check in shapes_checks
        for finding in shapes_findings(shapes_check, graphs, validator)[0]
        if finding.severity is FindingSeverity.VIOLATION
    ]
    actual = Counter(_violation_of(finding) for finding in reported)
    wanted = Counter(check.expected_violations)
    findings = [
        _missing(violation) for violation in sorted((wanted - actual).elements(), key=_order)
    ] + [_unexpected(finding) for finding in _surplus(reported, actual - wanted)]
    return finished_result(
        check.check_id,
        CheckKind.TEST_DATA,
        summary=_summary(check, findings),
        findings=findings,
        maximum_listed=limits.maximum_findings_per_check,
    )


def _summary(check: TestDataCheck, findings: list[CheckFinding]) -> str:
    if findings:
        return f"{plural(len(findings), 'result')} differ from what the test data expects."
    if not check.expected_violations:
        return "The test data conforms to the shapes, as it should."
    expected = plural(len(check.expected_violations), "expected violation")
    return f"The shapes report exactly the {expected}."


def _violation_of(finding: CheckFinding) -> ShapeViolation:
    return ShapeViolation(focus=finding.focus or "", rule=finding.rule or "")


def _surplus(findings: list[CheckFinding], surplus: Counter[ShapeViolation]) -> list[CheckFinding]:
    """Of the reported findings, as many of each violation as were not expected."""
    left = Counter(surplus)
    kept: list[CheckFinding] = []
    for finding in findings:
        violation = _violation_of(finding)
        if left[violation] > 0:
            left[violation] -= 1
            kept.append(finding)
    return kept


def _order(violation: ShapeViolation) -> tuple[str, str]:
    return (violation.focus, violation.rule)


def _missing(violation: ShapeViolation) -> CheckFinding:
    return CheckFinding(
        message=f"Expected {violation.rule} on {violation.focus}; the shapes did not report it.",
        severity=FindingSeverity.VIOLATION,
        focus=violation.focus,
        rule=violation.rule,
        involved_triples=(),
    )


def _unexpected(finding: CheckFinding) -> CheckFinding:
    return CheckFinding(
        message=f"Not expected: {finding.message}",
        severity=FindingSeverity.VIOLATION,
        focus=finding.focus,
        rule=finding.rule,
        involved_triples=finding.involved_triples,
    )
