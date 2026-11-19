"""The rules of a data model version's readiness for the task its reviewed examples state (I-216;
ADR-0045, D1-D11).

Readiness is computed, never stored: a claim about one exact version and the cases it holds,
never inferred from a green report or from an agent's turn ending. The cases are the version's
own isolated examples and the questions asked over them (X-05); a pinned library's shapes and
questions are its own and need no example here (D10). Everything it reads at a version is
exact (the commit, its pins, the document versions its examples quote), so a verdict is kept
in memory for its version once computed; one with a case that could not run is computed
again, as the check results are (`check_result_cache.py`).

- **Positive example** (an example that must conform, `expected_violations: []`): its test
  data check must pass, and its output must be admitted as instance data is, through the
  terms gate, the reasoning and the shapes on the closure (`InstanceDataService.check`, D2).
- **Negative example** (it names its expected violations): its test data check must pass,
  so the shapes still report exactly those (D4).
- **Question** over an example: it must give its expected answer; one naming an example the
  version lacks cannot run, so it withholds readiness. A deliberate zero-answer
  question passes as a negative test; only a question that recovers declared rows over a
  positive example is the positive witness (D6).
- **Evidence rehearsal** of each positive example: one known statement through normal
  evidence admission, with the example's source and quoted input (D2, D3). The case is
  `not_checked` where no rehearsal is given (`rehearsals`), so no version is ready without it.
- **Shape terms**: each of the version's own shapes items names only classes and properties
  the terms gate admits (D7, `shape_term_references.py`).

The verdict (D10): `fail` if a case fails, else `cannot_run` if one could not run, else
`not_checked` (not exercised) while a case was not checked or a positive example, a
question recovering its rows over one, or a rehearsal is missing; else `pass`: ready for
these cases, no more.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.project.item_contents import CheckedGraph
from dmw.kernel.checks import CheckStatus, ExactSolutions

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from dmw.content.project.check_requests import VersionChecks
    from dmw.content.services.change_sets.instance_data import CheckedInstanceData
    from dmw.content.services.change_sets.shape_term_references import UnresolvedShapeTerm
    from dmw.kernel.checks import (
        CheckReport,
        CheckResult,
        CompetencyQuestionCheck,
        TestDataCheck,
    )
    from dmw.kernel.refs import CollectionVersionRef

LISTED_FINDINGS: Final = 20
"""A case lists at most this many of its problems; `finding_count` counts them all."""


class ReadinessCaseKind(StrEnum):
    POSITIVE_EXAMPLE = "positive_example"
    NEGATIVE_EXAMPLE = "negative_example"
    EVIDENCE_REHEARSAL = "evidence_rehearsal"
    QUESTION = "question"
    SHAPE_TERMS = "shape_terms"


@dataclass(frozen=True, slots=True)
class ReadinessCase:
    kind: ReadinessCaseKind
    check_id: str
    """The `VersionRef` of the example, question or shapes item, as its check names it."""
    title: str | None
    status: CheckStatus
    summary: str
    witness: bool = False
    """A positive example that conforms and is admitted, its evidence rehearsal, or a question that
    recovered its declared rows over one: what readiness needs at least one of each of."""
    findings: tuple[str, ...] = ()
    """Its problems in the checks' own words, as a check's findings: the screen names their terms
    by name, never by IRI, which a summary could not."""
    finding_count: int = 0


@dataclass(frozen=True, slots=True)
class DataModelReadiness:
    version: CollectionVersionRef
    status: CheckStatus
    """`pass`: ready for these cases; `not_checked`: not exercised (D6, D10)."""
    summary: str
    cases: tuple[ReadinessCase, ...]


def readiness_cases(
    checks: VersionChecks,
    results: Mapping[str, CheckResult],
    admissions: Mapping[str, CheckedInstanceData],
    shape_terms: Mapping[str, Sequence[UnresolvedShapeTerm]],
    rehearsals: Mapping[str, ReadinessCase] | None = None,
) -> tuple[ReadinessCase, ...]:
    """The cases of the module docstring, in the version's order: examples (each positive one
    with its rehearsal), questions over examples, shapes items. `results` are the version's
    check results by check ID; `rehearsals` each positive example's evidence rehearsal by its
    check ID, `not_checked` where none is given."""
    cases: list[ReadinessCase] = []
    admitted: set[str] = set()
    """The positive examples that conform and are admitted: a question witnesses only over one."""
    for example in checks.test_data:
        result = results.get(example.check_id)
        if example.expected_violations:
            cases.append(
                _from_result(
                    ReadinessCaseKind.NEGATIVE_EXAMPLE, example.check_id, example.title, result
                )
            )
            continue
        case = _positive_example(
            example.check_id, example.title, result, admissions[example.check_id]
        )
        if case.witness:
            admitted.add(example.check_id)
        cases.append(case)
        cases.append((rehearsals or {}).get(example.check_id) or _not_rehearsed(example))
    for question in checks.question_checks[CheckedGraph.MODEL]:
        if question.test_data is None:
            continue  # asked over the pooled examples: no fixed data, no case (X-05)
        case = _from_result(
            ReadinessCaseKind.QUESTION,
            question.check_id,
            question.title,
            results.get(question.check_id),
        )
        if (
            case.status is CheckStatus.PASSED
            and _recovers_rows(question)
            and question.test_data in admitted
        ):
            case = ReadinessCase(
                case.kind, case.check_id, case.title, case.status, case.summary, witness=True
            )
        cases.append(case)
    for shapes in checks.shapes_checks[CheckedGraph.MODEL]:
        unresolved = shape_terms.get(shapes.check_id, ())
        case = ReadinessCase(
            kind=ReadinessCaseKind.SHAPE_TERMS,
            check_id=shapes.check_id,
            title=shapes.title,
            status=CheckStatus.FAILED if unresolved else CheckStatus.PASSED,
            summary=(
                f"{_counted(len(unresolved), 'term')} the shapes name "
                f"{_is(len(unresolved))} not in the data model."
                if unresolved
                else "Every class and property the shapes name is in the data model."
            ),
        )
        cases.append(
            _with_findings(
                case,
                (
                    f"<{term.iri}> ({term.where}, no {term.role} of the data model)"
                    for term in unresolved
                ),
            )
        )
    return tuple(cases)


def readiness_verdict(cases: Sequence[ReadinessCase]) -> tuple[CheckStatus, str]:
    """The verdict of the module docstring, and a sentence saying why."""
    counted = {status: sum(case.status is status for case in cases) for status in CheckStatus}
    if counted[CheckStatus.FAILED]:
        return (
            CheckStatus.FAILED,
            f"Not ready: {counted[CheckStatus.FAILED]} of {len(cases)} cases "
            f"{_agreeing(counted[CheckStatus.FAILED], 'fails', 'fail')}.",
        )
    if counted[CheckStatus.CANNOT_RUN]:
        return (
            CheckStatus.CANNOT_RUN,
            f"Not ready: {counted[CheckStatus.CANNOT_RUN]} of {len(cases)} cases could not be "
            "checked.",
        )
    missing = [
        text
        for kind, text in (
            (ReadinessCaseKind.POSITIVE_EXAMPLE, "no example's output would be accepted"),
            (ReadinessCaseKind.QUESTION, "no question finds its expected answers in one"),
            (
                ReadinessCaseKind.EVIDENCE_REHEARSAL,
                "no quoted example gives an answer the data model alone does not",
            ),
        )
        if not any(case.kind is kind and case.witness for case in cases)
    ]
    if counted[CheckStatus.NOT_CHECKED]:
        unchecked = counted[CheckStatus.NOT_CHECKED]
        missing.append(f"{unchecked} of {len(cases)} cases {_is(unchecked)} not checked")
    if missing:
        return CheckStatus.NOT_CHECKED, f"Not shown yet: {'; '.join(missing)}."
    return CheckStatus.PASSED, f"Ready for these {len(cases)} cases."


def rehearsal_case(
    evidence: ReadinessCase,
    admission: CheckedInstanceData,
    control: CheckReport | None,
    questions: Sequence[CompetencyQuestionCheck],
) -> ReadinessCase:
    """A positive example's evidence rehearsal (D2, D3): `evidence` says whether its quote is
    found in its passage; then each question asked over the example must give its expected
    answer over the admitted output, which the admission asked them over. The witness: the
    quote is found and a question recovers its declared rows there, every value bound, rows
    `control` (the same questions over the data model alone) does not give."""
    if evidence.status is not CheckStatus.PASSED:
        return evidence
    answered = [(question, _result_of(admission.report, question)) for question in questions]
    for status in (CheckStatus.FAILED, CheckStatus.CANNOT_RUN):
        stopped = [
            f"{question.title}: {'not asked' if result is None else result.summary}"
            for question, result in answered
            if (CheckStatus.CANNOT_RUN if result is None else result.status) is status
        ]
        if stopped:
            verb = "could not run" if status is CheckStatus.CANNOT_RUN else "failed"
            summary = f"Over its accepted output, {_counted(len(stopped), 'question')} {verb}."
            return _with_findings(replace(evidence, status=status, summary=summary), stopped)
    recovered = [
        question
        for question, result in answered
        if result is not None and result.status is CheckStatus.PASSED and _recovers_rows(question)
    ]
    controls = [(question, _result_of(control, question)) for question in recovered]
    alone = [question for question, result in controls if _passes(result)]
    witness = any(
        result is not None and result.status is CheckStatus.FAILED for _, result in controls
    )
    unknown = [
        question
        for question, result in controls
        if result is None or result.status not in {CheckStatus.PASSED, CheckStatus.FAILED}
    ]
    # A summary names no question: a question's title starts with its ID, which a finding
    # loses on screen and a sentence would not (P-F).
    if not witness and unknown:
        summary = "Could not check its questions against the data model alone."
        cannot = replace(evidence, status=CheckStatus.CANNOT_RUN, summary=summary)
        return _with_findings(cannot, (question.title for question in unknown))
    found = "Its quote is found in its passage and its output would be accepted"
    if witness:
        return replace(
            evidence, summary=f"{found}; a question finds its expected answers there.", witness=True
        )
    if alone:
        summary = f"{found}; the data model alone already answers the questions listed."
        return _with_findings(replace(evidence, summary=summary), (q.title for q in alone))
    return replace(evidence, summary=f"{found}; no question finds its expected answers there.")


def _result_of(report: CheckReport | None, question: CompetencyQuestionCheck) -> CheckResult | None:
    if report is None:
        return None
    return next((r for r in report.results if r.check_id == question.check_id), None)


def _passes(result: CheckResult | None) -> bool:
    return result is not None and result.status is CheckStatus.PASSED


def _recovers_rows(question: CompetencyQuestionCheck) -> bool:
    """Whether the question expects exact rows, at least one, every value bound."""
    expected = question.expected
    return (
        isinstance(expected, ExactSolutions)
        and bool(expected.rows)
        and all(value is not None for row in expected.rows for value in row)
    )


def _not_rehearsed(example: TestDataCheck) -> ReadinessCase:
    return ReadinessCase(
        ReadinessCaseKind.EVIDENCE_REHEARSAL,
        example.check_id,
        example.title,
        CheckStatus.NOT_CHECKED,
        "Not exercised: no known statement of this example is rehearsed through evidence "
        "admission yet.",
    )


def _from_result(
    kind: ReadinessCaseKind, check_id: str, title: str | None, result: CheckResult | None
) -> ReadinessCase:
    if result is None:
        return ReadinessCase(
            kind,
            check_id,
            title,
            CheckStatus.CANNOT_RUN,
            "This version's checks have no result for it.",
        )
    return ReadinessCase(kind, check_id, title, result.status, result.summary)


def _positive_example(
    check_id: str,
    title: str,
    result: CheckResult | None,
    admission: CheckedInstanceData,
) -> ReadinessCase:
    """Its test data check and its admission as instance data, the worse of the two."""
    checked = _from_result(ReadinessCaseKind.POSITIVE_EXAMPLE, check_id, title, result)
    admitted = admission.status
    if admitted is CheckStatus.FAILED or (
        admitted is CheckStatus.CANNOT_RUN and checked.status is not CheckStatus.FAILED
    ):
        summary = (
            "Its output would not be accepted."
            if admitted is CheckStatus.FAILED
            else "Whether its output would be accepted could not be checked."
        )
        refused = ReadinessCase(checked.kind, check_id, title, admitted, summary)
        return _with_findings(
            refused,
            (problem.reason for problem in admission.problems),
            admission.problems_found,
        )
    if checked.status is not CheckStatus.PASSED:
        return checked
    return ReadinessCase(
        checked.kind,
        check_id,
        title,
        CheckStatus.PASSED,
        f"{checked.summary} Its output would be accepted.",
        witness=True,
    )


def _with_findings(
    case: ReadinessCase, problems: Iterable[str], count: int | None = None
) -> ReadinessCase:
    """`case` listing its problems as its findings; `count` of them all, if more were found
    than `problems` holds."""
    listed = tuple(problems)
    found = len(listed) if count is None else count
    return replace(case, findings=listed[:LISTED_FINDINGS], finding_count=found)


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def _is(count: int) -> str:
    return "is" if count == 1 else "are"


def _agreeing(count: int, one: str, more: str) -> str:
    return one if count == 1 else more
