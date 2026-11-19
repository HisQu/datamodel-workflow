"""Whether a merged data model version is ready for the task its reviewed examples state (I-216;
ADR-0045, D1-D11).

Readiness is computed, never stored: a claim about one exact version and the cases it holds,
never inferred from a green report or from an agent's turn ending. The cases are the version's
own isolated examples and the questions asked over them (X-05); a pinned library's shapes and
questions are its own and need no example here (D10).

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

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.content.project.check_requests import version_checks_at
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.services.change_sets.shape_term_references import unresolved_shape_terms
from dmw.content.services.context import in_worker_thread
from dmw.kernel.checks import CheckStatus, ExactSolutions

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.project.check_requests import VersionChecks
    from dmw.content.services.change_sets.instance_data import (
        CheckedInstanceData,
        InstanceDataService,
    )
    from dmw.content.services.change_sets.shape_term_references import UnresolvedShapeTerm
    from dmw.content.services.context import ContentContext
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.checks import CheckReport, CheckResult, TestDataCheck
    from dmw.kernel.refs import CollectionVersionRef

_LISTED_PROBLEMS: Final = 3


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


@dataclass(frozen=True, slots=True)
class DataModelReadiness:
    version: CollectionVersionRef
    status: CheckStatus
    """`pass`: ready for these cases; `not_checked`: not exercised (D6, D10)."""
    summary: str
    cases: tuple[ReadinessCase, ...]


@final
class DataModelReadinessService:
    __slots__ = ("_context", "_instance_data", "_ontology")

    def __init__(
        self,
        context: ContentContext,
        ontology: OntologyService,
        instance_data: InstanceDataService,
    ) -> None:
        self._context = context
        self._ontology = ontology
        self._instance_data = instance_data

    async def readiness(
        self, version: CollectionVersionRef, report: CheckReport
    ) -> DataModelReadiness:
        """The version's readiness from `report`, the model's check report at `version` the
        caller already holds, and one admission of each positive example's output, which
        the result cache answers again."""
        context = self._context
        checks = await in_worker_thread(
            lambda: version_checks_at(context.open_store(version.collection_id), version.commit)
        )
        admissions = {
            example.check_id: await self._instance_data.check(
                version, prefixes="", statements=(example.data.turtle.decode(),)
            )
            for example in checks.test_data
            if not example.expected_violations
        }
        model = await self._ontology.model_graph(version)
        kinds = {iri: term.kind for iri, term in model.terms.items()}
        syntax = context.item_files.rdf.syntax
        limit = context.item_files.rdf.limits.maximum_item_triples
        shape_terms = await in_worker_thread(
            lambda: {
                shapes.check_id: unresolved_shape_terms(
                    syntax.parse_turtle(shapes.shapes.turtle, maximum_triples=limit).triples,
                    kinds,
                )
                for shapes in checks.shapes_checks[CheckedGraph.MODEL]
            }
        )
        cases = readiness_cases(
            checks, {result.check_id: result for result in report.results}, admissions, shape_terms
        )
        status, summary = readiness_verdict(cases)
        return DataModelReadiness(version=version, status=status, summary=summary, cases=cases)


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
        expected = question.expected
        recovers_rows = isinstance(expected, ExactSolutions) and bool(expected.rows)
        if case.status is CheckStatus.PASSED and recovers_rows and question.test_data in admitted:
            case = ReadinessCase(
                case.kind, case.check_id, case.title, case.status, case.summary, witness=True
            )
        cases.append(case)
    for shapes in checks.shapes_checks[CheckedGraph.MODEL]:
        unresolved = shape_terms.get(shapes.check_id, ())
        cases.append(
            ReadinessCase(
                kind=ReadinessCaseKind.SHAPE_TERMS,
                check_id=shapes.check_id,
                title=shapes.title,
                status=CheckStatus.FAILED if unresolved else CheckStatus.PASSED,
                summary=_shape_terms_summary(unresolved),
            )
        )
    return tuple(cases)


def readiness_verdict(cases: Sequence[ReadinessCase]) -> tuple[CheckStatus, str]:
    """The verdict of the module docstring, and a sentence saying why."""
    counted = {status: sum(case.status is status for case in cases) for status in CheckStatus}
    if counted[CheckStatus.FAILED]:
        return (
            CheckStatus.FAILED,
            f"Not ready: {counted[CheckStatus.FAILED]} of {len(cases)} cases fail.",
        )
    if counted[CheckStatus.CANNOT_RUN]:
        return (
            CheckStatus.CANNOT_RUN,
            f"Not ready: {counted[CheckStatus.CANNOT_RUN]} of {len(cases)} cases could not run.",
        )
    missing = [
        text
        for kind, text in (
            (ReadinessCaseKind.POSITIVE_EXAMPLE, "no positive example conforms and is admitted"),
            (ReadinessCaseKind.QUESTION, "no question recovers its expected rows over one"),
            (
                ReadinessCaseKind.EVIDENCE_REHEARSAL,
                "no known statement is rehearsed through evidence admission",
            ),
        )
        if not any(case.kind is kind and case.witness for case in cases)
    ]
    if counted[CheckStatus.NOT_CHECKED]:
        missing.append(f"{counted[CheckStatus.NOT_CHECKED]} of {len(cases)} cases are not checked")
    if missing:
        return CheckStatus.NOT_CHECKED, f"Not exercised: {'; '.join(missing)}."
    return CheckStatus.PASSED, f"Ready for these {len(cases)} cases."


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
            "The version's checks hold no result for it.",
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
        reasons = "; ".join(problem.reason for problem in admission.problems[:_LISTED_PROBLEMS])
        verb = "is refused" if admitted is CheckStatus.FAILED else "could not be checked"
        return ReadinessCase(
            checked.kind,
            check_id,
            title,
            admitted,
            f"Its output {verb} as instance data{': ' + reasons if reasons else '.'}",
        )
    if checked.status is not CheckStatus.PASSED:
        return checked
    return ReadinessCase(
        checked.kind,
        check_id,
        title,
        CheckStatus.PASSED,
        f"{checked.summary} Admitted as instance data.",
        witness=True,
    )


def _shape_terms_summary(unresolved: Sequence[UnresolvedShapeTerm]) -> str:
    if not unresolved:
        return "Every class and property the shapes name is in the data model."
    listed = ", ".join(
        f"<{term.iri}> ({term.where}, no {term.role} of the data model)"
        for term in unresolved[:_LISTED_PROBLEMS]
    )
    more = len(unresolved) - _LISTED_PROBLEMS
    return f"Unresolved: {listed}{f', and {more} more' if more > 0 else ''}."
