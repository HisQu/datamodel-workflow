"""What a check result says it checked, and test data (H-01, X-05): a competency question
passes only by giving its expected answer and its result names the question; test data is
checked alone with the model, and its shapes must report exactly what it expects, so data
that must fail shows whether a shape still fires. Fictional ontologies only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.kernel.checks import (
    CannotRunReason,
    CheckKind,
    CheckRequest,
    CheckStatus,
    CompetencyQuestionCheck,
    ExactSolutions,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
    ShapeViolation,
    TestDataCheck,
    overall_status,
)
from tests.data.shacl_engines import ENGINE_UNDER_TEST
from tests.fictional_ontologies import (
    CLASS_LABEL_SHAPES_TURTLE,
    CORE_TURTLE,
    EXAMPLES_TURTLE,
    GEROLD,
    PERSON_NAME_SHAPES_TURTLE,
    PERSONS_QUERY,
    PREFIXES,
)

if TYPE_CHECKING:
    from dmw.kernel.checks import CheckReport

LIMITS: Final = CheckLimits(
    maximum_input_triples=1_000,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=100,
    maximum_findings_per_check=10,
    maximum_checks_per_run=1_000,
)
pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("every_shacl_engine")]

CORE: Final = RdfGraphSource(name="core", turtle=CORE_TURTLE.encode())
NAMES: Final = ShapesCheck(
    check_id="names",
    shapes=RdfGraphSource(name="names", turtle=PERSON_NAME_SHAPES_TURTLE.encode()),
    inference=InferenceMode.OWL_2_RL,
    title="Persons have names",
)
NAMELESS_GEROLD: Final = RdfGraphSource(name="nameless", turtle=EXAMPLES_TURTLE.encode())
"""Gerold lives in a monastery, so OWL 2 RL makes him a Person, and he has no name."""
NAMED_GEROLD: Final = RdfGraphSource(
    name="named", turtle=(EXAMPLES_TURTLE + 'ex:gerold ex:name "Gerold" .\n').encode()
)
MISSING_NAME: Final = ShapeViolation(focus=GEROLD, rule="sh:MinCountConstraintComponent")


async def _run(request: CheckRequest) -> CheckReport:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        return await engine.run_checks(request)
    finally:
        await engine.stop()


def _request(
    *,
    test_data: tuple[TestDataCheck, ...] = (),
    questions: tuple[CompetencyQuestionCheck, ...] = (),
    data: tuple[RdfGraphSource, ...] = (),
) -> CheckRequest:
    return CheckRequest(
        model=(CORE,),
        data=data,
        shapes_checks=(NAMES,),
        competency_question_checks=questions,
        run_consistency_checks=False,
        test_data_checks=test_data,
    )


def _test_data(check_id: str, data: RdfGraphSource, *expected: ShapeViolation) -> TestDataCheck:
    return TestDataCheck(
        check_id=check_id, title=f"Test data {check_id}", data=data, expected_violations=expected
    )


def _persons(*, test_data: str | None = None) -> CompetencyQuestionCheck:
    return CompetencyQuestionCheck(
        check_id="persons",
        title="Who is a person?",
        query=PERSONS_QUERY,
        expected=ExactSolutions(("person",), ((GEROLD,),)),
        inference=InferenceMode.OWL_2_RL,
        test_data=test_data,
    )


async def test_a_question_without_a_query_is_not_checked_and_its_result_names_it() -> None:
    # Spec: H-01: a question passes only by giving its expected answer, and every result
    # names the question it answers; with no query nothing runs.
    report = await _run(_request(questions=(replace(_persons(), query=None),)))
    names, question = report.results

    assert question.status is CheckStatus.NOT_CHECKED
    assert question.title == "Who is a person?"
    assert question.solution_count is None
    assert names.title == "Persons have names"


async def test_questions_that_are_not_checked_never_make_a_passing_report_alone() -> None:
    # Spec: H-01: a question without an expected answer never passes; next to checks that
    # passed it needs no acknowledgement, so it leaves their pass.
    assert overall_status([CheckStatus.NOT_CHECKED]) is CheckStatus.NOT_CHECKED
    assert overall_status([CheckStatus.PASSED, CheckStatus.NOT_CHECKED]) is CheckStatus.PASSED
    assert overall_status([CheckStatus.CANNOT_RUN, CheckStatus.NOT_CHECKED]) is (
        CheckStatus.CANNOT_RUN
    )


@pytest.mark.parametrize(
    ("data", "expected", "status"),
    [
        pytest.param(NAMED_GEROLD, (), CheckStatus.PASSED, id="must conform, conforms"),
        pytest.param(NAMELESS_GEROLD, (MISSING_NAME,), CheckStatus.PASSED, id="must fail, fails"),
        pytest.param(NAMED_GEROLD, (MISSING_NAME,), CheckStatus.FAILED, id="shape stops firing"),
        pytest.param(NAMELESS_GEROLD, (), CheckStatus.FAILED, id="unexpected violation"),
    ],
)
async def test_test_data_passes_only_when_the_shapes_report_exactly_what_it_expects(
    data: RdfGraphSource, expected: tuple[ShapeViolation, ...], status: CheckStatus
) -> None:
    # Spec: X-05: test data, including data that must fail, is checked alone with the model.
    report = await _run(_request(test_data=(_test_data("gerold", data, *expected),)))
    _, result = report.results

    assert (result.kind, result.status, result.title) == (
        CheckKind.TEST_DATA,
        status,
        "Test data gerold",
    )


async def test_a_shape_that_stops_firing_is_named_in_the_failure() -> None:
    # Spec: X-05: without negative tests a shape that never fires looks like a pass.
    report = await _run(_request(test_data=(_test_data("gerold", NAMED_GEROLD, MISSING_NAME),)))
    (finding,) = report.results[1].findings

    assert finding.message == (
        f"Expected sh:MinCountConstraintComponent on {GEROLD}; the shapes did not report it."
    )


async def test_test_data_never_joins_the_checked_data_or_other_test_data() -> None:
    # Spec: X-05: each test data runs in its own check graph.
    report = await _run(
        _request(
            test_data=(
                _test_data("nameless", NAMELESS_GEROLD, MISSING_NAME),
                _test_data("named", NAMED_GEROLD),
            ),
            questions=(_persons(),),
        )
    )
    names, nameless, named, persons = report.results

    assert names.status is CheckStatus.PASSED
    assert (nameless.status, named.status) == (CheckStatus.PASSED, CheckStatus.PASSED)
    assert persons.status is CheckStatus.FAILED


async def test_a_violation_of_the_model_itself_is_not_held_against_test_data() -> None:
    # Spec: X-05: test data expects what the shapes report on its own nodes; the model's
    # own violations are the model's shapes check's.
    unlabelled = RdfGraphSource(
        name="unlabelled", turtle=(PREFIXES + "ex:Abbey a owl:Class .\n").encode()
    )
    labels = ShapesCheck(
        check_id="labels",
        shapes=RdfGraphSource(name="labels", turtle=CLASS_LABEL_SHAPES_TURTLE.encode()),
        inference=InferenceMode.NONE,
    )
    report = await _run(
        replace(
            _request(test_data=(_test_data("named", NAMED_GEROLD),)),
            model=(CORE, unlabelled),
            shapes_checks=(NAMES, labels),
        )
    )
    _, model_labels, named = report.results

    assert model_labels.status is CheckStatus.FAILED
    assert named.status is CheckStatus.PASSED


async def test_a_violation_on_a_literal_of_test_data_counts_against_it() -> None:
    # Spec: X-05; NFR-5: only an IRI can be the model's, so a literal's violation is never
    # left out to make test data pass.
    short_codes = ShapesCheck(
        check_id="codes",
        shapes=RdfGraphSource(
            name="codes",
            turtle=(
                PREFIXES + "ex:CodeShape a sh:NodeShape ; sh:targetObjectsOf ex:code ;"
                " sh:minLength 3 .\n"
            ).encode(),
        ),
        inference=InferenceMode.NONE,
    )
    coded = RdfGraphSource(name="coded", turtle=(PREFIXES + 'ex:gerold ex:code "x" .\n').encode())
    report = await _run(
        replace(_request(test_data=(_test_data("coded", coded),)), shapes_checks=(short_codes,))
    )

    assert report.results[-1].status is CheckStatus.FAILED


async def test_a_question_asked_over_test_data_reads_the_model_and_that_data_only() -> None:
    # Spec: X-05: a question may name the test data it runs on.
    other = RdfGraphSource(
        name="other", turtle=(PREFIXES + "ex:ulrich ex:livesIn ex:sonstwo .\n").encode()
    )
    report = await _run(
        _request(
            test_data=(_test_data("nameless", NAMELESS_GEROLD, MISSING_NAME),),
            questions=(_persons(test_data="nameless"),),
            data=(other,),
        )
    )

    assert report.results[-1].status is CheckStatus.PASSED


async def test_a_question_asked_over_missing_test_data_cannot_run() -> None:
    # Spec: X-05; NFR-5: what cannot be checked is never a pass.
    report = await _run(_request(questions=(_persons(test_data="nowhere"),)))
    question = report.results[-1]

    assert question.status is CheckStatus.CANNOT_RUN
    assert question.cannot_run_reason is CannotRunReason.INVALID_INPUT
    assert question.title == "Who is a person?"
