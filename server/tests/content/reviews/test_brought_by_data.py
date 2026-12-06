"""A result's check shows the result's own findings (the orchestrator, 7 Dec; RG's extraction
test of 4 Dec: 37 data model warnings buried the one about the result). What the same shapes
warn about on the data model alone is the data model's own: counted in the summary, not
listed, by the review's rule (R-3). Violations and the acceptance gate stay as the engine gave
them (K-9; Sol r1: a finding's identity can match two constraints). Pure; fictional IRIs only."""

from __future__ import annotations

from dataclasses import replace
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


def _report(*results: CheckResult) -> CheckReport:
    return CheckReport(
        engine="fictional", asserted_triple_count=3, inferred_triple_count=3, results=results
    )


def test_the_data_models_own_warnings_are_counted_not_listed() -> None:
    model = (_shapes(QUALITY, UNDEFINED, UNDEFINED), _shapes(DATES))
    head = (_consistent(), _shapes(QUALITY, UNDEFINED, UNDEFINED), _shapes(DATES, OPEN_DATE))

    quality, dates = brought_by_data(head, model)[1:]

    assert (quality.status, quality.findings, quality.finding_count) == (CheckStatus.PASSED, (), 0)
    assert quality.summary == (
        "This data conforms to the shapes. 2 more warnings or infos the data model has without"
        " this data: the Data model page lists them."
    )
    assert dates == head[2], "the data's own warning, as the engine gave it"


def test_a_violation_stays_and_refuses_the_data_even_where_the_data_model_alone_has_it() -> None:
    # Sol r1's witness: a new violation can carry an old one's identity (two minCount
    # constraints, one message), so no violation is ever read as the data model's own.
    model = (_shapes(QUALITY, UNLABELLED, UNDEFINED),)
    head = (_consistent(), _shapes(QUALITY, UNLABELLED, UNDEFINED))

    narrowed = brought_by_data(head, model)

    quality = narrowed[1]
    assert (quality.status, quality.findings, quality.violation_count) == (
        CheckStatus.FAILED,
        (UNLABELLED,),
        1,
    )
    assert quality.summary.startswith("1 violation of the shapes.")
    before, after = acceptance_gate(_report(*head)), acceptance_gate(_report(*narrowed))
    assert after.status is before.status is CheckStatus.FAILED
    assert [r.violation_count for r in after.blocking] == [
        r.violation_count for r in before.blocking
    ]


def test_a_check_not_listed_whole_on_either_side_stays_as_the_engine_gave_it() -> None:
    # Sol r1: past the engine's listing limit a list proves no attribution.
    head = (_shapes(QUALITY, UNDEFINED, OPEN_DATE),)
    cut_head = (replace(head[0], finding_count=102),)
    cut_model = (
        CheckResult(
            check_id=QUALITY,
            kind=CheckKind.SHAPES,
            status=CheckStatus.PASSED,
            summary="",
            cannot_run_reason=None,
            findings=(UNDEFINED,),
            finding_count=102,
            solution_count=None,
        ),
    )
    stopped = (
        CheckResult(
            check_id=QUALITY,
            kind=CheckKind.SHAPES,
            status=CheckStatus.CANNOT_RUN,
            summary="Timed out.",
            cannot_run_reason=None,
            findings=(),
            finding_count=0,
            solution_count=None,
        ),
    )

    assert brought_by_data(cut_head, (_shapes(QUALITY, UNDEFINED),)) == cut_head
    assert brought_by_data(head, cut_model) == head
    assert brought_by_data(head, stopped) == head, "a control that did not run proves nothing"
    assert brought_by_data(head, ()) == head
