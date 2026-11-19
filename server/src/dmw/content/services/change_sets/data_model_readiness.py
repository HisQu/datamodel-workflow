"""Whether a merged data model version is ready for the task its reviewed examples state (I-216;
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
from typing import TYPE_CHECKING, Final, Protocol, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import FewShotExampleVersion
from dmw.content.project.check_requests import version_checks_at
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.project_repository import read_item_version
from dmw.content.services.change_sets.shape_term_references import unresolved_shape_terms
from dmw.content.services.context import in_worker_thread
from dmw.kernel.bounded_cache import BoundedCache
from dmw.kernel.checks import CheckStatus, ExactSolutions
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import SEGMENT_SEPARATOR, SegmentRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from dmw.content.domain.documents import CorpusDocument
    from dmw.content.project.check_requests import VersionChecks
    from dmw.content.project.item_contents import FewShotExampleContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.services.change_sets.instance_data import (
        CheckedInstanceData,
        InstanceDataService,
    )
    from dmw.content.services.change_sets.shape_term_references import UnresolvedShapeTerm
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.checks import (
        CheckReport,
        CheckResult,
        CompetencyQuestionCheck,
        TestDataCheck,
    )
    from dmw.kernel.refs import CollectionVersionRef

_LISTED_PROBLEMS: Final = 3
MAXIMUM_KEPT_VERDICTS: Final = 64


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


class QuoteAnchoring(Protocol):
    """Whether a quote lies in a passage, by the rule the evidence of submitted instance data
    is anchored with (module C's, W-6), injected so B imports nothing of C."""

    def refusal(self, document: CorpusDocument, passage: SegmentRef, quote: str) -> str | None:
        """Why `quote` cannot be anchored in `passage` of `document`; `None` if it can."""
        ...


@final
class DataModelReadinessService:
    __slots__ = (
        "_context",
        "_corpora",
        "_instance_data",
        "_ontology",
        "_quote_anchoring",
        "_verdicts",
    )

    def __init__(
        self,
        context: ContentContext,
        ontology: OntologyService,
        instance_data: InstanceDataService,
        corpora: CorpusService,
        quote_anchoring: QuoteAnchoring | None,
    ) -> None:
        """`quote_anchoring` is `None` in compositions without module C: no rehearsal runs."""
        self._context = context
        self._ontology = ontology
        self._instance_data = instance_data
        self._corpora = corpora
        self._quote_anchoring = quote_anchoring
        self._verdicts: BoundedCache[CollectionVersionRef, DataModelReadiness] = BoundedCache(
            MAXIMUM_KEPT_VERDICTS
        )

    async def readiness(
        self, version: CollectionVersionRef, report: CheckReport
    ) -> DataModelReadiness:
        """The version's readiness from `report`, the model's check report at `version` the
        caller already holds, and one admission of each positive example's output with the
        questions asked over it, which the result cache answers again."""
        kept = self._verdicts.get(version)
        if kept is not None:
            return kept
        context = self._context

        def read() -> tuple[VersionChecks, dict[str, FewShotExampleContent | None]]:
            store = context.open_store(version.collection_id)
            checks = version_checks_at(store, version.commit)
            return checks, {
                example.check_id: _example_content(store, example.check_id, context.item_files)
                for example in checks.test_data
                if not example.expected_violations
            }

        checks, examples = await in_worker_thread(read)
        asked = {
            check_id: tuple(
                replace(question, test_data=None)
                for question in checks.question_checks[CheckedGraph.MODEL]
                if question.test_data == check_id
            )
            for check_id in examples
        }
        positives = [example for example in checks.test_data if example.check_id in examples]
        admissions = {
            example.check_id: await self._instance_data.check(
                version,
                prefixes="",
                statements=(example.data.turtle.decode(),),
                questions=asked[example.check_id],
            )
            for example in positives
        }
        rehearsals: dict[str, ReadinessCase] = {}
        settled = True
        for example in positives:
            check_id = example.check_id
            evidence, resolved = await self._evidence(
                version, example, examples[check_id], admissions[check_id]
            )
            settled = settled and resolved
            control = (
                await self._instance_data.answers_without_data(version, asked[check_id])
                if evidence.status is CheckStatus.PASSED and asked[check_id]
                else None
            )
            rehearsals[check_id] = rehearsal_case(
                evidence, admissions[check_id], control, asked[check_id]
            )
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
            checks,
            {result.check_id: result for result in report.results},
            admissions,
            shape_terms,
            rehearsals,
        )
        status, summary = readiness_verdict(cases)
        readiness = DataModelReadiness(version=version, status=status, summary=summary, cases=cases)
        if settled and all(case.status is not CheckStatus.CANNOT_RUN for case in cases):
            self._verdicts.put(version, readiness)
        return readiness

    async def _evidence(
        self,
        version: CollectionVersionRef,
        example: TestDataCheck,
        content: FewShotExampleContent | None,
        admission: CheckedInstanceData,
    ) -> tuple[ReadinessCase, bool]:
        """Whether the example's input, as the quote, is found in the passage its source
        names, as a submission's evidence must be (D2); not exercised where its output is
        not admitted, it names no passage, no module anchors quotes here, or the passage is
        outside this project's corpora. With it, whether the outcome is settled: a source
        that is not in this project's corpora (yet) or cannot be read now is read again."""

        def case(status: CheckStatus, summary: str) -> ReadinessCase:
            return ReadinessCase(
                ReadinessCaseKind.EVIDENCE_REHEARSAL,
                example.check_id,
                example.title,
                status,
                summary,
            )

        anchoring = self._quote_anchoring
        reason = _unexercised(admission, content, anchors=anchoring is not None)
        if reason is not None or anchoring is None or content is None or content.source is None:
            return case(CheckStatus.NOT_CHECKED, f"Not exercised: {reason}"), True
        passage = SegmentRef.parse(content.source)
        if not await self._in_own_corpora(version, passage.document):
            return case(
                CheckStatus.NOT_CHECKED,
                "Not exercised: its source is not in this project's corpora.",
            ), False
        try:
            document = (await self._corpora.open_document(passage.document)).document
        except DmwError as error:
            if error.code not in {ErrorCode.RESOURCE_NOT_FOUND, ErrorCode.CONTENT_STORE_FAILED}:
                raise
            return case(CheckStatus.CANNOT_RUN, f"Evidence: {error.message}"), False
        refusal = anchoring.refusal(document, passage, content.input_text)
        if refusal is not None:
            return case(CheckStatus.FAILED, f"Evidence: {refusal}"), True
        return case(CheckStatus.PASSED, "Its quote is found in its passage."), True

    async def _in_own_corpora(self, version: CollectionVersionRef, document: VersionRef) -> bool:
        """Whether `document` is in a corpus of the project `version` belongs to. A reader of
        the project may read its corpora, never another project's (S2): so a document of
        another project and one that does not exist read alike, with the same record
        reads."""
        records = self._context.records
        await records.ensure_ready()
        location = await records.item_locations.collection_of(document.item_id)
        own = await records.collections.find(version.collection_id)
        corpus = await records.collections.find(location or version.collection_id)
        return (
            location is not None
            and own is not None
            and corpus is not None
            and corpus.kind is CollectionKind.CORPUS
            and corpus.project_id == own.project_id
        )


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
            return replace(
                evidence,
                status=status,
                summary=f"Over its admitted output: {'; '.join(stopped[:_LISTED_PROBLEMS])}",
            )
    recovered = [
        question
        for question, result in answered
        if result is not None and result.status is CheckStatus.PASSED and _recovers_rows(question)
    ]
    alone = [q for q in recovered if _passes(_result_of(control, q))]
    witness = len(recovered) > len(alone)
    found = "Its quote is found in its passage and its output is admitted"
    if witness:
        summary = f"{found}; a question recovers its declared rows there."
    elif alone:
        summary = f"{found}; the data model alone already answers {alone[0].title}."
    else:
        summary = f"{found}; no question recovers declared rows there."
    return replace(evidence, summary=summary, witness=witness)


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


def _unexercised(
    admission: CheckedInstanceData, content: FewShotExampleContent | None, *, anchors: bool
) -> str | None:
    """Why the example's evidence cannot be rehearsed, settled at its version; `None` if it can."""
    if admission.status is not CheckStatus.PASSED:
        return "its output is not admitted."
    if content is None or content.source is None or SEGMENT_SEPARATOR not in content.source:
        return "the example names no passage its text is quoted from."
    if not anchors:
        return "no quote can be anchored here."
    return None


def _example_content(
    store: VersionStore, check_id: str, codec: ItemFileCodec
) -> FewShotExampleContent | None:
    """The example item a test data check names, for its source and input text."""
    item = read_item_version(store, VersionRef.parse(check_id), codec)
    return item.content if isinstance(item, FewShotExampleVersion) else None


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
