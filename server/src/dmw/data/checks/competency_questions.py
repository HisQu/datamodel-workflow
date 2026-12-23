"""Competency questions as SPARQL on the model and data (FR-MODEL-4).

A question passes only when its query gives the expected answer (H-01). One without a query
is `not_checked` and runs nothing; one without an expected answer runs, so a query that
does not parse still shows, and is `not_checked` with its count.

Queries run read-only on the run dataset (`CheckGraphs.query`), up to the limit. A SPARQL
engine may follow `SERVICE` to other servers over HTTP, so a query that names `SERVICE`, or
hides keywords in `\\u` escapes, is refused before it runs: a check must never make the
server call out.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Final

from dmw.data.checks.dataset.ports import AskAnswer, TripleCount
from dmw.data.checks.outcomes import (
    CheckCannotRun,
    finished_result,
    not_checked_result,
    plural,
)
from dmw.data.sparql_guard import federation_problem
from dmw.kernel.checks import (
    AtLeastOneSolution,
    BooleanAnswer,
    CannotRunReason,
    CheckFinding,
    CheckKind,
    ExactSolutions,
    FindingSeverity,
)

if TYPE_CHECKING:
    from dmw.data.checks.dataset.check_graphs import CheckGraphs
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckResult, CompetencyQuestionCheck, ExpectedAnswer

type _Row = tuple[str | None, ...]

_NO_EXPECTED_ANSWER: Final = "no expected answer, so nothing is checked."


def run_competency_question_check(
    check: CompetencyQuestionCheck, dataset: CheckGraphs, limits: CheckLimits
) -> CheckResult:
    if check.query is None:
        return not_checked_result(check.check_id, "No query yet, so nothing is checked.")
    _refuse_federated_query(check.query)
    answer = dataset.query(check.query, check.inference, limits.maximum_query_solutions)
    if isinstance(answer, AskAnswer):
        return _boolean_result(check, value=answer.value, limits=limits)
    if answer.truncated:
        raise CheckCannotRun(
            CannotRunReason.RESULT_TOO_LARGE,
            f"The query gives more than {limits.maximum_query_solutions} results "
            "(data.checks.maximum_query_solutions).",
        )
    if isinstance(answer, TripleCount):
        return _counted_result(check, answer.count, limits)
    return _solutions_result(check, answer.variables, list(answer.rows), limits, dataset)


def _refuse_federated_query(query: str) -> None:
    problem = federation_problem(query, "The query")
    if problem is not None:
        raise CheckCannotRun(CannotRunReason.INVALID_QUERY, problem)


def _boolean_result(
    check: CompetencyQuestionCheck, *, value: bool, limits: CheckLimits
) -> CheckResult:
    expected = check.expected
    if expected is None:
        return replace(
            not_checked_result(
                check.check_id, f"The answer is {str(value).lower()}; {_NO_EXPECTED_ANSWER}"
            ),
            solution_count=int(value),
        )
    if not isinstance(expected, BooleanAnswer):
        raise _mismatched(expected, "an ASK query")
    findings = (
        []
        if value == expected.value
        else [_violation(f"Expected {str(expected.value).lower()}, got {str(value).lower()}.")]
    )
    return _done(
        check,
        "Gave the expected answer." if not findings else findings[0].message,
        findings,
        limits,
        None,
    )


def _solutions_result(
    check: CompetencyQuestionCheck,
    variables: tuple[str, ...],
    rows: list[_Row],
    limits: CheckLimits,
    dataset: CheckGraphs,
) -> CheckResult:
    expected = check.expected
    if expected is None:  # a row that binds nothing answers nothing
        rows = [row for row in rows if any(value is not None for value in row)]
    if not isinstance(expected, ExactSolutions):
        return _counted_result(check, len(rows), limits)
    if set(expected.variables) != set(variables):
        message = (
            f"The query selects {sorted(variables)}, "
            f"the expected result has {sorted(expected.variables)}."
        )
        return _done(check, message, [_violation(message)], limits, len(rows))
    positions = [variables.index(variable) for variable in expected.variables]
    actual = Counter(tuple(row[position] for position in positions) for row in rows)
    wanted = Counter(_normalised_row(row, dataset) for row in expected.rows)
    findings = [
        _violation(f"Missing solution {_row_text(expected.variables, row)}.")
        for row in sorted((wanted - actual).elements(), key=str)
    ] + [
        _violation(f"Unexpected solution {_row_text(expected.variables, row)}.")
        for row in sorted((actual - wanted).elements(), key=str)
    ]
    summary = (
        f"Gave exactly the {plural(len(rows), 'expected solution')}."
        if not findings
        else f"{plural(len(findings), 'solution')} differ from the expected result."
    )
    return _done(check, summary, findings, limits, len(rows))


def _counted_result(check: CompetencyQuestionCheck, count: int, limits: CheckLimits) -> CheckResult:
    expected = check.expected
    if expected is None:
        return replace(
            not_checked_result(
                check.check_id, f"Gave {plural(count, 'result')}; {_NO_EXPECTED_ANSWER}"
            ),
            solution_count=count,
        )
    if not isinstance(expected, AtLeastOneSolution):
        raise _mismatched(expected, "a query with solutions")
    findings = [] if count else [_violation("Expected at least one result, got none.")]
    summary = f"Gave {plural(count, 'result')}." if count else findings[0].message
    return _done(check, summary, findings, limits, count)


def _done(
    check: CompetencyQuestionCheck,
    summary: str,
    findings: list[CheckFinding],
    limits: CheckLimits,
    solution_count: int | None,
) -> CheckResult:
    result = finished_result(
        check.check_id,
        CheckKind.COMPETENCY_QUESTION,
        summary=summary,
        findings=findings,
        maximum_listed=limits.maximum_findings_per_check,
    )
    return replace(result, solution_count=solution_count)


def _violation(message: str) -> CheckFinding:
    return CheckFinding(
        message=message,
        severity=FindingSeverity.VIOLATION,
        focus=None,
        rule=None,
        involved_triples=(),
    )


def _mismatched(expected: ExpectedAnswer, query_kind: str) -> CheckCannotRun:
    return CheckCannotRun(
        CannotRunReason.INVALID_EXPECTED_RESULT,
        f"An expected result of kind {type(expected).__name__} does not fit {query_kind}.",
    )


def _normalised_row(row: _Row, dataset: CheckGraphs) -> _Row:
    """An expected row in the form the dataset prints, so equal terms compare equal however
    they were written."""
    return tuple(None if term is None else dataset.canonical_term(term) for term in row)


def _row_text(variables: tuple[str, ...], row: _Row) -> str:
    return ", ".join(
        f"?{variable} = {term or 'unbound'}" for variable, term in zip(variables, row, strict=True)
    )
