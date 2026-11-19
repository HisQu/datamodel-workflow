"""Spec: I-216 (ADR-0045, D2, D4, D6, D7, D10). A version is ready only when a reviewed
positive example is admitted as instance data, a question recovers its declared rows over
it, its evidence is rehearsed, and every case passes. A zero-answer question is a valid
negative test but no witness; a shape naming a property the data model lacks fails
readiness, as the terms gate would refuse data using it. Fictional terms only."""

from __future__ import annotations

from dataclasses import replace
from typing import Final

import pytest

from dmw.content.process.selectors import OntologyTermKind
from dmw.content.project.check_requests import VersionChecks
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.services.change_sets.instance_data import CheckedInstanceData, InstanceProblem
from dmw.content.services.change_sets.readiness_cases import (
    ReadinessCase,
    ReadinessCaseKind,
    readiness_cases,
    readiness_verdict,
    rehearsal_case,
)
from dmw.content.services.change_sets.shape_term_references import (
    ShapeTermRole,
    UnresolvedShapeTerm,
    unresolved_shape_terms,
)
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    BooleanAnswer,
    CheckKind,
    CheckReport,
    CheckResult,
    CheckStatus,
    CompetencyQuestionCheck,
    ExactSolutions,
    ExpectedAnswer,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
    ShapeViolation,
    TestDataCheck,
)

EX: Final = "urn:example:"
SHAPES: Final = ShapesCheck(
    check_id="shapes@1",
    shapes=RdfGraphSource(name="shapes", turtle=b""),
    inference=InferenceMode.OWL_2_RL,
    title="Figures",
)
POSITIVE: Final = TestDataCheck(
    check_id="positive@1",
    title="A known figure",
    data=RdfGraphSource(name="positive", turtle=b""),
    expected_violations=(),
)
NEGATIVE: Final = TestDataCheck(
    check_id="negative@1",
    title="A figure without a year",
    data=RdfGraphSource(name="negative", turtle=b""),
    expected_violations=(ShapeViolation(focus=f"<{EX}f>", rule="sh:MinCountConstraintComponent"),),
)
ADMITTED: Final = CheckedInstanceData(
    statements=(),
    problems=(),
    report=CheckReport(
        engine="test",
        asserted_triple_count=1,
        inferred_triple_count=1,
        results=(
            CheckResult(
                check_id=CONSISTENCY_CHECK_ID,
                kind=CheckKind.CONSISTENCY,
                status=CheckStatus.PASSED,
                summary="No contradiction.",
                cannot_run_reason=None,
                findings=(),
                finding_count=0,
                solution_count=None,
            ),
        ),
    ),
)
REFUSED: Final = CheckedInstanceData(
    statements=(),
    problems=(InstanceProblem(0, f"<{EX}source> is no property of the bound data model."),),
    report=None,
)


REHEARSED: Final = ReadinessCase(
    ReadinessCaseKind.EVIDENCE_REHEARSAL,
    POSITIVE.check_id,
    POSITIVE.title,
    CheckStatus.PASSED,
    "Rehearsed.",
    witness=True,
)


def _question(check_id: str, expected: ExpectedAnswer, test_data: str) -> CompetencyQuestionCheck:
    return CompetencyQuestionCheck(
        check_id=check_id,
        title=check_id,
        query="SELECT ?amount WHERE { ?f <urn:example:amount> ?amount }",
        expected=expected,
        inference=InferenceMode.OWL_2_RL,
        test_data=test_data,
    )


AMOUNT: Final = _question(
    "amount@1",
    ExactSolutions(("amount",), (('"640"^^<http://www.w3.org/2001/XMLSchema#decimal>',),)),
    POSITIVE.check_id,
)
NO_UNSOURCED: Final = _question("unsourced@1", ExactSolutions(("amount",), ()), POSITIVE.check_id)


def _result(check_id: str, status: CheckStatus, kind: CheckKind) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        kind=kind,
        status=status,
        summary=f"{check_id} {status}.",
        cannot_run_reason=None,
        findings=(),
        finding_count=0,
        solution_count=None,
    )


def _checks(*questions: CompetencyQuestionCheck) -> VersionChecks:
    return VersionChecks(
        model=(),
        data=(),
        test_data=(POSITIVE, NEGATIVE),
        shapes_checks={CheckedGraph.MODEL: [SHAPES], CheckedGraph.PROCESS: []},
        question_checks={CheckedGraph.MODEL: list(questions), CheckedGraph.PROCESS: []},
    )


def _verdict(
    *,
    questions: tuple[CompetencyQuestionCheck, ...] = (AMOUNT, NO_UNSOURCED),
    positive: CheckStatus = CheckStatus.PASSED,
    admission: CheckedInstanceData = ADMITTED,
    statuses: dict[str, CheckStatus] | None = None,
    unresolved: tuple[UnresolvedShapeTerm, ...] = (),
    rehearsal: ReadinessCase | None = REHEARSED,
) -> tuple[CheckStatus, str]:
    """`rehearsal`: the positive example's evidence rehearsal; `None`: none was given."""
    results = {
        POSITIVE.check_id: _result(POSITIVE.check_id, positive, CheckKind.TEST_DATA),
        NEGATIVE.check_id: _result(NEGATIVE.check_id, CheckStatus.PASSED, CheckKind.TEST_DATA),
        **{
            question.check_id: _result(
                question.check_id,
                (statuses or {}).get(question.check_id, CheckStatus.PASSED),
                CheckKind.COMPETENCY_QUESTION,
            )
            for question in questions
        },
    }
    cases = readiness_cases(
        _checks(*questions),
        results,
        {POSITIVE.check_id: admission},
        {SHAPES.check_id: unresolved},
        {POSITIVE.check_id: rehearsal} if rehearsal is not None else None,
    )
    return readiness_verdict(cases)


def test_an_admitted_example_with_a_question_recovering_its_rows_is_ready() -> None:
    """The zero-answer question beside it passes as a negative test (D6)."""
    status, summary = _verdict()

    assert status is CheckStatus.PASSED
    assert summary == "Ready for these 6 cases."


def test_a_zero_answer_question_alone_is_no_witness() -> None:
    status, summary = _verdict(questions=(NO_UNSOURCED,))

    assert status is CheckStatus.NOT_CHECKED
    assert "no question finds its expected answers" in summary


def test_a_question_that_only_asks_for_some_answer_is_no_witness() -> None:
    """D6: merely returning something is too weak; a positive question declares its rows."""
    yes = _question("any@1", BooleanAnswer(value=True), POSITIVE.check_id)

    assert _verdict(questions=(yes,))[0] is CheckStatus.NOT_CHECKED


def test_an_example_refused_as_instance_data_fails_readiness() -> None:
    """D2: conforming as test data is not enough; the output must pass the terms gate too."""
    status, _summary = _verdict(admission=REFUSED)
    cases = readiness_cases(
        _checks(AMOUNT),
        {POSITIVE.check_id: _result(POSITIVE.check_id, CheckStatus.PASSED, CheckKind.TEST_DATA)},
        {POSITIVE.check_id: REFUSED},
        {},
    )

    assert status is CheckStatus.FAILED
    (example,) = (case for case in cases if case.kind is ReadinessCaseKind.POSITIVE_EXAMPLE)
    assert example.status is CheckStatus.FAILED
    assert any("is no property of the bound data model" in f for f in example.findings)
    assert "<" not in example.summary


def test_a_refused_examples_findings_count_every_problem_the_admission_found() -> None:
    """The admission lists its first problems and counts them all; the case says the count,
    so "listed" and "in total" differ when there are more (cut 2, Sol round 1)."""
    many = replace(REFUSED, problem_count=75)
    cases = readiness_cases(
        _checks(AMOUNT),
        {POSITIVE.check_id: _result(POSITIVE.check_id, CheckStatus.PASSED, CheckKind.TEST_DATA)},
        {POSITIVE.check_id: many},
        {},
    )

    (example,) = (case for case in cases if case.kind is ReadinessCaseKind.POSITIVE_EXAMPLE)
    assert len(example.findings) == len(REFUSED.problems)
    assert example.finding_count == 75


def test_a_question_over_a_refused_example_is_no_witness() -> None:
    """Rows recovered from an example the admission refuses show nothing about admitted data."""
    cases = readiness_cases(
        _checks(AMOUNT),
        {
            POSITIVE.check_id: _result(POSITIVE.check_id, CheckStatus.PASSED, CheckKind.TEST_DATA),
            AMOUNT.check_id: _result(
                AMOUNT.check_id, CheckStatus.PASSED, CheckKind.COMPETENCY_QUESTION
            ),
        },
        {POSITIVE.check_id: REFUSED},
        {},
    )

    (question,) = (case for case in cases if case.kind is ReadinessCaseKind.QUESTION)
    assert not question.witness


def test_a_failing_question_fails_readiness_whatever_else_passes() -> None:
    status, summary = _verdict(statuses={NO_UNSOURCED.check_id: CheckStatus.FAILED})

    assert status is CheckStatus.FAILED
    assert summary == "Not ready: 1 of 6 cases fails."


def test_the_verdict_counts_failing_cases_in_agreeing_number() -> None:
    """Round 1 on cut 2: a historian reads the sentence; one case fails, two fail."""
    failing = {AMOUNT.check_id: CheckStatus.FAILED, NO_UNSOURCED.check_id: CheckStatus.FAILED}

    assert _verdict(statuses=failing)[1] == "Not ready: 2 of 6 cases fail."


def test_a_shape_naming_an_undeclared_property_fails_readiness() -> None:
    unresolved = (UnresolvedShapeTerm(f"{EX}source", ShapeTermRole.PROPERTY, "sh:path"),)

    assert _verdict(unresolved=unresolved)[0] is CheckStatus.FAILED
    (case,) = (
        case
        for case in readiness_cases(
            _checks(), {}, {POSITIVE.check_id: ADMITTED}, {SHAPES.check_id: unresolved}
        )
        if case.kind is ReadinessCaseKind.SHAPE_TERMS
    )
    assert any(f"<{EX}source>" in finding for finding in case.findings)
    assert "<" not in case.summary


@pytest.mark.parametrize(
    ("shapes", "expected"),
    [
        pytest.param(
            "ex:S sh:targetClass ex:Figure ; sh:property [ sh:path ex:amount ] .",
            set(),
            id="declared terms resolve",
        ),
        pytest.param(
            "ex:S sh:targetClass ex:Figure ; sh:property [ sh:path ex:source ; sh:minCount 1 ] .",
            {(f"{EX}source", ShapeTermRole.PROPERTY, "sh:path")},
            id="an undeclared required property",
        ),
        pytest.param(
            "ex:S sh:targetClass ex:Disclosure .",
            {(f"{EX}Disclosure", ShapeTermRole.CLASS, "sh:targetClass")},
            id="an undeclared target class",
        ),
        pytest.param(
            "ex:S sh:targetClass ex:Figure ; "
            "sh:property [ sh:path ex:amount ; sh:class ex:amount ] .",
            {(f"{EX}amount", ShapeTermRole.CLASS, "sh:class")},
            id="a property named as a class",
        ),
        pytest.param(
            "ex:S sh:targetClass ex:Figure ; sh:property [ sh:path "
            "( ex:amount [ sh:inversePath ex:inverse ] "
            "[ sh:alternativePath ( ex:amount ex:other ) ] ) ] .",
            {
                (f"{EX}inverse", ShapeTermRole.PROPERTY, "sh:path"),
                (f"{EX}other", ShapeTermRole.PROPERTY, "sh:path"),
            },
            id="terms inside complex paths",
        ),
        pytest.param(
            "ex:S sh:targetClass ex:Figure ; sh:property [ sh:path ex:amount ; "
            "sh:equals ex:same ; sh:disjoint ex:apart ; sh:lessThan ex:more ; "
            "sh:lessThanOrEquals ex:most ] .",
            {
                (f"{EX}same", ShapeTermRole.PROPERTY, "sh:equals"),
                (f"{EX}apart", ShapeTermRole.PROPERTY, "sh:disjoint"),
                (f"{EX}more", ShapeTermRole.PROPERTY, "sh:lessThan"),
                (f"{EX}most", ShapeTermRole.PROPERTY, "sh:lessThanOrEquals"),
            },
            id="properties a comparison constraint names",
        ),
        pytest.param(
            "ex:S sh:targetClass owl:Class ; sh:property [ sh:path rdfs:label ; sh:datatype "
            "xsd:string ] ; sh:targetNode ex:anyone .",
            set(),
            id="W3C terms and individuals need no declaration",
        ),
    ],
)
def test_shapes_name_only_terms_the_terms_gate_admits(
    shapes: str, expected: set[tuple[str, ShapeTermRole, str]]
) -> None:
    turtle = (
        f"@prefix ex: <{EX}> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
        "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n" + shapes
    )
    triples = OxigraphRdfSyntax().parse_turtle(turtle.encode(), maximum_triples=100).triples
    kinds = {
        f"{EX}Figure": OntologyTermKind.CLASS,
        f"{EX}amount": OntologyTermKind.DATATYPE_PROPERTY,
    }

    found = unresolved_shape_terms(triples, kinds)

    assert {(term.iri, term.role, term.where) for term in found} == expected


def test_without_its_evidence_rehearsal_no_version_is_ready() -> None:
    """D2: until a known statement is rehearsed through evidence admission, the rehearsal
    case is not exercised, so readiness is never claimed early."""
    status, summary = _verdict(rehearsal=None)

    assert status is CheckStatus.NOT_CHECKED
    assert "no example is checked against the passage it quotes" in summary


def test_a_question_naming_an_example_the_version_lacks_withholds_readiness() -> None:
    dangling = _question("dangling@1", ExactSolutions(("amount",), ()), "an-example-gone")
    checks = _checks(AMOUNT, dangling)
    results = {
        POSITIVE.check_id: _result(POSITIVE.check_id, CheckStatus.PASSED, CheckKind.TEST_DATA),
        NEGATIVE.check_id: _result(NEGATIVE.check_id, CheckStatus.PASSED, CheckKind.TEST_DATA),
        AMOUNT.check_id: _result(
            AMOUNT.check_id, CheckStatus.PASSED, CheckKind.COMPETENCY_QUESTION
        ),
        dangling.check_id: _result(
            dangling.check_id, CheckStatus.CANNOT_RUN, CheckKind.COMPETENCY_QUESTION
        ),
    }
    cases = readiness_cases(
        checks, results, {POSITIVE.check_id: ADMITTED}, {}, {POSITIVE.check_id: REHEARSED}
    )

    assert dangling.check_id in {case.check_id for case in cases}
    assert readiness_verdict(cases)[0] is CheckStatus.CANNOT_RUN


QUOTE_FOUND: Final = ReadinessCase(
    ReadinessCaseKind.EVIDENCE_REHEARSAL,
    POSITIVE.check_id,
    POSITIVE.title,
    CheckStatus.PASSED,
    "Its quote is found in its passage.",
)


def _answers(*questions: tuple[CompetencyQuestionCheck, CheckStatus]) -> CheckReport:
    """A report holding the reasoning's result and these questions' results."""
    assert ADMITTED.report is not None
    results = tuple(
        _result(question.check_id, status, CheckKind.COMPETENCY_QUESTION)
        for question, status in questions
    )
    return replace(ADMITTED.report, results=(*ADMITTED.report.results, *results))


def _admitted_with(*questions: tuple[CompetencyQuestionCheck, CheckStatus]) -> CheckedInstanceData:
    """An admission whose report also holds the example's questions, asked over its output."""
    return CheckedInstanceData(statements=(), problems=(), report=_answers(*questions))


MODEL_ALONE_MISSES: Final = _answers((AMOUNT, CheckStatus.FAILED))
"""The data model without the example's triples does not give the amount."""


def test_a_known_fact_recovered_over_the_admitted_output_is_the_rehearsal_witness() -> None:
    """D2, D3: the quote is found and a question recovers its declared rows over what was
    admitted, which the data model alone does not give; with every other case passing, it is
    ready."""
    rehearsal = rehearsal_case(
        QUOTE_FOUND, _admitted_with((AMOUNT, CheckStatus.PASSED)), MODEL_ALONE_MISSES, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.PASSED
    assert rehearsal.witness
    assert _verdict(rehearsal=rehearsal)[0] is CheckStatus.PASSED


def test_a_question_the_data_model_alone_answers_is_no_witness() -> None:
    """Rows the data model gives without the example show nothing about what was admitted."""
    rehearsal = rehearsal_case(
        QUOTE_FOUND,
        _admitted_with((AMOUNT, CheckStatus.PASSED)),
        _answers((AMOUNT, CheckStatus.PASSED)),
        (AMOUNT,),
    )

    assert rehearsal.status is CheckStatus.PASSED
    assert not rehearsal.witness
    assert "the data model alone already answers" in rehearsal.summary


def test_an_expected_row_with_an_unbound_value_is_no_witness() -> None:
    """An OPTIONAL query expecting nothing bound recovers no known fact."""
    unbound = _question("unbound@1", ExactSolutions(("amount",), ((None,),)), POSITIVE.check_id)
    rehearsal = rehearsal_case(
        QUOTE_FOUND,
        _admitted_with((unbound, CheckStatus.PASSED)),
        _answers((unbound, CheckStatus.FAILED)),
        (unbound,),
    )

    assert not rehearsal.witness


def test_wrong_evidence_fails_readiness() -> None:
    refused = replace(
        QUOTE_FOUND, status=CheckStatus.FAILED, summary="Evidence: the quote is not in the passage."
    )

    rehearsal = rehearsal_case(
        refused, _admitted_with((AMOUNT, CheckStatus.PASSED)), MODEL_ALONE_MISSES, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.FAILED
    assert not rehearsal.witness
    assert _verdict(rehearsal=rehearsal)[0] is CheckStatus.FAILED


def test_a_question_failing_over_the_admitted_output_fails_the_rehearsal() -> None:
    rehearsal = rehearsal_case(
        QUOTE_FOUND, _admitted_with((AMOUNT, CheckStatus.FAILED)), MODEL_ALONE_MISSES, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.FAILED
    assert any(AMOUNT.title in finding for finding in rehearsal.findings)


def test_a_zero_answer_question_over_the_admitted_output_passes_but_witnesses_nothing() -> None:
    """D6: a deliberate zero-answer question still passes; it shows no known fact."""
    rehearsal = rehearsal_case(
        QUOTE_FOUND,
        _admitted_with((NO_UNSOURCED, CheckStatus.PASSED)),
        _answers((NO_UNSOURCED, CheckStatus.PASSED)),
        (NO_UNSOURCED,),
    )

    assert rehearsal.status is CheckStatus.PASSED
    assert not rehearsal.witness
    assert _verdict(rehearsal=rehearsal)[0] is CheckStatus.NOT_CHECKED


def test_a_question_the_admission_did_not_ask_cannot_run() -> None:
    rehearsal = rehearsal_case(QUOTE_FOUND, ADMITTED, MODEL_ALONE_MISSES, (AMOUNT,))

    assert rehearsal.status is CheckStatus.CANNOT_RUN


@pytest.mark.parametrize(
    "control",
    [
        pytest.param(_answers((AMOUNT, CheckStatus.CANNOT_RUN)), id="the control could not run"),
        pytest.param(_answers(), id="the control gave no result"),
    ],
)
def test_a_control_that_did_not_complete_proves_no_witness_and_is_read_again(
    control: CheckReport,
) -> None:
    """Only a completed control that gives other rows shows the answer comes from what was
    admitted; anything less cannot run, so the verdict is read again (S1, review round 2)."""
    rehearsal = rehearsal_case(
        QUOTE_FOUND, _admitted_with((AMOUNT, CheckStatus.PASSED)), control, (AMOUNT,)
    )

    assert rehearsal.status is CheckStatus.CANNOT_RUN
    assert not rehearsal.witness
