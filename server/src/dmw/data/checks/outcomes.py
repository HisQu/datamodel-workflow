"""Building check results, the run's limits and its time budget.

A check that cannot finish raises `CheckCannotRun` inside the engine; the run turns it into
a `cannot_run` result. So no code path can report a check as passed that did not run to
the end.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    CannotRunReason,
    CheckKind,
    CheckResult,
    CheckStatus,
    FindingSeverity,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from dmw.kernel.checks import CheckFinding, CheckRequest


RUN_CHECK_ID: Final = "run"
"""The ID of the one result of a run refused before any check ran, or lost as a whole."""


@dataclass(frozen=True, slots=True)
class CheckLimits:
    maximum_input_triples: int
    maximum_inferred_triples: int
    maximum_run_seconds: float
    maximum_query_solutions: int
    maximum_findings_per_check: int
    maximum_checks_per_run: int


class CheckCannotRun(Exception):  # noqa: N818 - an outcome, not an error: it becomes a result
    """The check stopped before its end, for `reason`."""

    def __init__(self, reason: CannotRunReason, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message


@dataclass(frozen=True, slots=True)
class RunBudget:
    """The run's wall-clock deadline, on a monotonic clock."""

    deadline: float
    clock: Callable[[], float]
    maximum_run_seconds: float

    def require_time(self) -> None:
        if self.clock() >= self.deadline:
            raise CheckCannotRun(
                CannotRunReason.TIME_LIMIT_EXCEEDED,
                f"The run used its {self.maximum_run_seconds:g} seconds before this check "
                "could start (data.checks.maximum_run_seconds).",
            )


def cannot_run_result(
    check_id: str, kind: CheckKind, reason: CannotRunReason, message: str
) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        kind=kind,
        status=CheckStatus.CANNOT_RUN,
        summary=message,
        cannot_run_reason=reason,
        findings=(),
        finding_count=0,
        solution_count=None,
    )


def cannot_run_results(
    request: CheckRequest, reason: CannotRunReason, message: str
) -> tuple[CheckResult, ...]:
    """Every check the request names, in the run's order and with its title, as not run:
    a run that could not start, or whose worker was lost."""
    named: list[tuple[str, CheckKind, str | None]] = []
    if request.run_consistency_checks:
        named.append((CONSISTENCY_CHECK_ID, CheckKind.CONSISTENCY, None))
        named.append((UNSATISFIABLE_CLASSES_CHECK_ID, CheckKind.UNSATISFIABLE_CLASSES, None))
    named.extend((c.check_id, CheckKind.SHAPES, c.title) for c in request.shapes_checks)
    named.extend((c.check_id, CheckKind.TEST_DATA, c.title) for c in request.test_data_checks)
    named.extend(
        (c.check_id, CheckKind.COMPETENCY_QUESTION, c.title)
        for c in request.competency_question_checks
    )
    results = (
        (cannot_run_result(check_id, kind, reason, message), title)
        for check_id, kind, title in named
    )
    return tuple(
        result if title is None else replace(result, title=title) for result, title in results
    )


def lost_run_results(
    request: CheckRequest, reason: CannotRunReason, message: str
) -> tuple[CheckResult, ...]:
    """As `cannot_run_results`, for a run that was lost as a whole (its worker died or
    overran); a request that names no check gets the run's own result, so a lost run never
    reads as a pass."""
    return cannot_run_results(request, reason, message) or (
        cannot_run_result(RUN_CHECK_ID, CheckKind.RUN, reason, message),
    )


def not_checked_result(check_id: str, summary: str) -> CheckResult:
    """A competency question with nothing to compare (H-01): never a pass."""
    return CheckResult(
        check_id=check_id,
        kind=CheckKind.COMPETENCY_QUESTION,
        status=CheckStatus.NOT_CHECKED,
        summary=summary,
        cannot_run_reason=None,
        findings=(),
        finding_count=0,
        solution_count=None,
    )


def finished_result(
    check_id: str,
    kind: CheckKind,
    *,
    summary: str,
    findings: Sequence[CheckFinding],
    maximum_listed: int,
) -> CheckResult:
    """A check that ran to the end: it fails if any finding is a violation."""
    failed = any(finding.severity is FindingSeverity.VIOLATION for finding in findings)
    return CheckResult(
        check_id=check_id,
        kind=kind,
        status=CheckStatus.FAILED if failed else CheckStatus.PASSED,
        summary=summary,
        cannot_run_reason=None,
        findings=tuple(findings[:maximum_listed]),
        finding_count=len(findings),
        solution_count=None,
        violation_count=sum(finding.severity is FindingSeverity.VIOLATION for finding in findings),
    )


def plural(count: int, noun: str, plural_noun: str | None = None) -> str:
    """`1 result`, `2 results`; `plural_noun` for nouns that do not just add an s."""
    return f"{count} {noun}" if count == 1 else f"{count} {plural_noun or noun + 's'}"
