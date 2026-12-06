"""A result's check shows the result's own findings (the orchestrator, 7 Dec; RG's extraction
test of 4 Dec: 37 data model warnings buried the one about the result). What the same shapes
find on the data model alone is the data model's own: counted in the summary, not listed, and
it neither fails the check nor reaches the acceptance gate, the review's rule (R-3). Pure;
fictional IRIs only."""

from __future__ import annotations

from typing import Final

from dmw.content.reviews.shape_violations import brought_by_data
from dmw.kernel.checks import (
    CheckFinding,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    FindingSeverity,
    acceptance_gate,
)

QUALITY: Final = "01a00000-0000-7000-8000-000000000001@" + "1" * 40
DATES: Final = "01a00000-0000-7000-8000-000000000002@" + "2" * 40
TERM: Final = "<https://example.invalid/fictional#Benefice>"
RECORD: Final = "<urn:dmw:entity:record_1>"


def _finding(focus: str, message: str, severity: FindingSeverity) -> CheckFinding:
    return CheckFinding(
        message=message, severity=severity, focus=focus, rule="sh:sparql", involved_triples=()
    )


UNLABELLED: Final = _finding(TERM, "QP-1: give this term a label.", FindingSeverity.VIOLATION)
UNDEFINED: Final = _finding(TERM, "QP-3: give this term a definition.", FindingSeverity.WARNING)
OPEN_DATE: Final = _finding(RECORD, "A date record names its year.", FindingSeverity.WARNING)


def _shapes(check_id: str, *findings: CheckFinding) -> CheckResult:
    violations = sum(f.severity is FindingSeverity.VIOLATION for f in findings)
    return CheckResult(
        check_id=check_id,
        kind=CheckKind.SHAPES,
        status=CheckStatus.FAILED if violations else CheckStatus.PASSED,
        summary="As the engine words it.",
        cannot_run_reason=None,
        findings=findings,
        finding_count=len(findings),
        solution_count=None,
        title=check_id,
        violation_count=violations,
    )


def _consistent() -> CheckResult:
    return CheckResult(
        check_id="consistency",
        kind=CheckKind.CONSISTENCY,
        status=CheckStatus.PASSED,
        summary="Consistent.",
        cannot_run_reason=None,
        findings=(),
        finding_count=0,
        solution_count=None,
    )


def test_the_data_models_own_findings_are_counted_not_listed_and_never_refuse_the_data() -> None:
    # The data model lacks a label (a violation) and a definition; the result leaves a date open.
    model = (_shapes(QUALITY, UNLABELLED, UNDEFINED), _shapes(DATES))
    head = (_consistent(), _shapes(QUALITY, UNLABELLED, UNDEFINED), _shapes(DATES, OPEN_DATE))

    quality, dates = brought_by_data(head, model)[1:]

    assert (quality.status, quality.findings, quality.finding_count) == (
        CheckStatus.PASSED,
        (),
        0,
    )
    assert quality.violation_count == 0
    assert "2 more findings the data model has without this data" in quality.summary
    assert (dates.findings, dates.finding_count) == ((OPEN_DATE,), 1)
    report = CheckReport(
        engine="fictional", asserted_triple_count=3, inferred_triple_count=3, results=head
    )
    narrowed = CheckReport(
        engine="fictional",
        asserted_triple_count=3,
        inferred_triple_count=3,
        results=brought_by_data(head, model),
    )
    assert acceptance_gate(report).status is CheckStatus.FAILED, "the QP-1 refusal before"
    assert acceptance_gate(narrowed).status is CheckStatus.PASSED


def test_a_violation_the_data_brings_fails_its_check_beside_the_data_models_own() -> None:
    unnamed = _finding(RECORD, "A date record names its year.", FindingSeverity.VIOLATION)
    model = (_shapes(DATES, UNDEFINED),)

    (dates,) = brought_by_data((_shapes(DATES, unnamed, UNDEFINED),), model)

    assert (dates.status, dates.findings, dates.violation_count) == (
        CheckStatus.FAILED,
        (unnamed,),
        1,
    )
    assert dates.summary.startswith("1 violation of the shapes.")


def test_a_check_the_data_model_alone_does_not_reach_stays_as_the_engine_gave_it() -> None:
    head = (_shapes(DATES, OPEN_DATE),)

    assert brought_by_data(head, ()) == head, (
        "nothing found without the data: all of it is the data's"
    )
    assert brought_by_data(head, (_shapes(DATES),)) == head
