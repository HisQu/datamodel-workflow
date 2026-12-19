"""Competency questions as SPARQL on the model and data (FR-MODEL-4).

A question passes only when its query gives the expected answer (H-01). One without a query
is `not_checked` and runs nothing; one without an expected answer runs, so a query that
does not parse still shows, and is `not_checked` with its count.

Queries run read-only (`query`, never `update`) on the run's in-memory Oxigraph store.
Oxigraph would follow `SERVICE` to other servers over HTTP, so a query that names
`SERVICE`, or hides keywords in `\\u` escapes, is refused before it runs: a check must
never make the server call out. Solutions are read one by one, up to the limit.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pyoxigraph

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
    from collections.abc import Iterable, Iterator

    from dmw.data.checks.dataset.embedded.check_graphs import CheckGraphs
    from dmw.data.checks.outcomes import CheckLimits
    from dmw.kernel.checks import CheckResult, CompetencyQuestionCheck, ExpectedAnswer

type _Row = tuple[str | None, ...]

_PROBE_SUBJECT: Final = "<urn:dmw:check-run:probe>"
_NO_EXPECTED_ANSWER: Final = "no expected answer, so nothing is checked."


def run_competency_question_check(
    check: CompetencyQuestionCheck, graphs: CheckGraphs, limits: CheckLimits
) -> CheckResult:
    if check.query is None:
        return not_checked_result(check.check_id, "No query yet, so nothing is checked.")
    _refuse_federated_query(check.query)
    default_graph = graphs.sparql_graphs(check.inference)
    try:
        answer = graphs.sparql_store().query(
            check.query, default_graph=default_graph, named_graphs=graphs.context_graph_nodes()
        )
    except SyntaxError as error:
        raise CheckCannotRun(
            CannotRunReason.INVALID_QUERY, f"The query does not parse: {error}"
        ) from error
    if isinstance(answer, pyoxigraph.QueryBoolean):
        return _boolean_result(check, value=bool(answer), limits=limits)
    if isinstance(answer, pyoxigraph.QuerySolutions):
        variables = tuple(variable.value for variable in answer.variables)
        rows = _bounded(
            (tuple(_text(solution[variable]) for variable in variables) for solution in answer),
            limits,
        )
        return _solutions_result(check, variables, rows, limits)
    count = len(_bounded((str(triple) for triple in answer), limits))
    return _counted_result(check, count, limits)


def _refuse_federated_query(query: str) -> None:
    problem = federation_problem(query, "The query")
    if problem is not None:
        raise CheckCannotRun(CannotRunReason.INVALID_QUERY, problem)


def _bounded[ValueT](values: Iterable[ValueT], limits: CheckLimits) -> list[ValueT]:
    collected: list[ValueT] = []
    iterator: Iterator[ValueT] = iter(values)
    for value in iterator:
        if len(collected) >= limits.maximum_query_solutions:
            raise CheckCannotRun(
                CannotRunReason.RESULT_TOO_LARGE,
                f"The query gives more than {limits.maximum_query_solutions} results "
                "(data.checks.maximum_query_solutions).",
            )
        collected.append(value)
    return collected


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
    wanted = Counter(_normalised_row(row) for row in expected.rows)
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


def _normalised_row(row: _Row) -> _Row:
    return tuple(None if term is None else _normalised_term(term) for term in row)


def _normalised_term(text: str) -> str:
    """An expected term in the one N-Triples form Oxigraph prints, so equal terms compare
    equal however they were written."""
    try:
        (quad,) = pyoxigraph.parse(
            f"{_PROBE_SUBJECT} {_PROBE_SUBJECT} {text} .", pyoxigraph.RdfFormat.N_TRIPLES
        )
    except (SyntaxError, ValueError) as error:
        raise CheckCannotRun(
            CannotRunReason.INVALID_EXPECTED_RESULT,
            f"The expected term {text!r} is not an N-Triples IRI or literal: write an IRI in "
            "angle brackets (<https://…>), a literal in quotes.",
        ) from error
    if isinstance(quad.object, pyoxigraph.BlankNode):
        raise CheckCannotRun(
            CannotRunReason.INVALID_EXPECTED_RESULT,
            "An expected result cannot name blank nodes; they have no stable name.",
        )
    return str(quad.object)


def _text(term: object) -> str | None:
    return None if term is None else str(term)


def _row_text(variables: tuple[str, ...], row: _Row) -> str:
    return ", ".join(
        f"?{variable} = {term or 'unbound'}" for variable, term in zip(variables, row, strict=True)
    )
