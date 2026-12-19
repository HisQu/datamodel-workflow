"""The embedded check engine behind the check contract (FR-DATA-7, FR-MODEL-2, 4, 5): SHACL
with and without OWL 2 RL, competency questions, consistency, unsatisfiable classes, and
limits that make checks `cannot_run`, never a partial pass. Fictional ontologies only."""

from __future__ import annotations

import itertools
from typing import TYPE_CHECKING, Final

import pytest
from rdflib import OWL, RDF, Graph, Namespace

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    UNSATISFIABLE_CLASSES_CHECK_ID,
    AtLeastOneSolution,
    BooleanAnswer,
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
)
from tests.data.shacl_engines import ENGINE_UNDER_TEST
from tests.fictional_ontologies import (
    CLASS_LABEL_SHAPES_TURTLE,
    CONTRADICTING_EXAMPLES_TURTLE,
    CORE_TURTLE,
    EXAMPLES_TURTLE,
    FICTIONAL_NAMESPACE,
    GEROLD,
    INTERSECTION_CLASS_TURTLE,
    PERSON_NAME_SHAPES_TURTLE,
    PERSONS_QUERY,
    UNSATISFIABLE_CLASS_TURTLE,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.kernel.checks import CheckReport, CheckResult, ExpectedAnswer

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
EXAMPLES: Final = RdfGraphSource(name="examples", turtle=EXAMPLES_TURTLE.encode())


async def _run(
    *,
    model: tuple[RdfGraphSource, ...] = (CORE, EXAMPLES),
    shapes: tuple[ShapesCheck, ...] = (),
    questions: tuple[CompetencyQuestionCheck, ...] = (),
    consistency: bool = False,
    limits: CheckLimits = LIMITS,
    clock: Callable[[], float] | None = None,
) -> CheckReport:
    engine = (
        EmbeddedCheckEngine(
            limits,
            shacl_engine=ENGINE_UNDER_TEST.engine,
            reasoning_profile=ReasoningProfile.OWL_2_RL,
            maximum_concurrent_runs=1,
        )
        if clock is None
        else EmbeddedCheckEngine(
            limits,
            shacl_engine=ENGINE_UNDER_TEST.engine,
            reasoning_profile=ReasoningProfile.OWL_2_RL,
            maximum_concurrent_runs=1,
            clock=clock,
        )
    )
    engine.start()
    try:
        return await engine.run_checks(
            CheckRequest(
                model=model,
                data=(),
                shapes_checks=shapes,
                competency_question_checks=questions,
                run_consistency_checks=consistency,
            )
        )
    finally:
        await engine.stop()


def _shapes(check_id: str, turtle: str, inference: InferenceMode) -> ShapesCheck:
    return ShapesCheck(
        check_id=check_id,
        shapes=RdfGraphSource(name=check_id, turtle=turtle.encode()),
        inference=inference,
    )


def _question(
    query: str, expected: ExpectedAnswer | None, check_id: str = "question"
) -> CompetencyQuestionCheck:
    return CompetencyQuestionCheck(
        check_id=check_id,
        title=check_id,
        query=query,
        expected=expected,
        inference=InferenceMode.OWL_2_RL,
    )


def _only(report: CheckReport) -> CheckResult:
    (result,) = report.results
    return result


async def test_shapes_fail_only_when_owl_2_rl_entails_the_violating_fact() -> None:
    report = await _run(
        shapes=(
            _shapes("as-written", PERSON_NAME_SHAPES_TURTLE, InferenceMode.NONE),
            _shapes("with-inference", PERSON_NAME_SHAPES_TURTLE, InferenceMode.OWL_2_RL),
        )
    )
    as_written, with_inference = report.results

    assert as_written.status is CheckStatus.PASSED
    assert with_inference.status is CheckStatus.FAILED
    (finding,) = with_inference.findings
    assert (finding.focus, finding.message) == (GEROLD, "A person needs a name.")
    assert report.inferred_triple_count is not None
    assert report.inferred_triple_count > report.asserted_triple_count


async def test_tbox_shapes_pass_on_the_model_as_written() -> None:
    result = _only(
        await _run(shapes=(_shapes("labels", CLASS_LABEL_SHAPES_TURTLE, InferenceMode.NONE),))
    )

    assert result.status is CheckStatus.PASSED


@pytest.mark.parametrize(
    "written",
    ['"gerold"', '"gerold"^^<http://www.w3.org/2001/XMLSchema#string>'],
    ids=["plain", "typed"],
)
async def test_a_string_value_names_the_asserted_literal_on_every_engine(written: str) -> None:
    """RDF 1.1 makes `"a"` and `"a"^^xsd:string` one term; rdflib keeps the form it read,
    rudof writes the typed one, pySHACL on Oxigraph the plain one: findings name the form the
    data holds."""
    named = RdfGraphSource(
        name="named",
        turtle=f"@prefix ex: <{FICTIONAL_NAMESPACE}> .\nex:gerold ex:name {written} .".encode(),
    )
    shapes = f"""@prefix ex: <{FICTIONAL_NAMESPACE}> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:NameShape a sh:NodeShape ; sh:targetSubjectsOf ex:name ;
    sh:property [ sh:path ex:name ; sh:pattern "^[A-Z]" ; sh:message "Capitalised." ] ;
    sh:sparql [ a sh:SPARQLConstraint ; sh:message "Lower case: {{?value}}." ;
        sh:select "SELECT $this ?value WHERE {{ $this ex:name ?value }}" ] .
"""
    result = _only(
        await _run(
            model=(CORE, EXAMPLES, named),
            shapes=(_shapes("names", shapes, InferenceMode.NONE),),
        )
    )

    by_rule = {finding.rule: finding for finding in result.findings}
    (involved,) = by_rule["sh:PatternConstraintComponent"].involved_triples
    assert (
        involved.n_triples
        == f"<{FICTIONAL_NAMESPACE}gerold> <{FICTIONAL_NAMESPACE}name> {written} ."
    )
    assert involved.asserted
    assert by_rule["sh:SPARQLConstraintComponent"].message == "Lower case: gerold."


async def test_a_sparql_constraint_that_names_service_cannot_run() -> None:
    federated = f"""@prefix ex: <{FICTIONAL_NAMESPACE}> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:Remote a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:sparql [ a sh:SPARQLConstraint ; sh:message "never runs" ;
        sh:select '''SELECT $this WHERE {{
            SERVICE <http://example.invalid/sparql> {{ $this ?p ?o }}
        }}''' ] .
"""
    result = _only(await _run(shapes=(_shapes("remote", federated, InferenceMode.NONE),)))

    assert result.status is CheckStatus.CANNOT_RUN
    assert result.cannot_run_reason is CannotRunReason.INVALID_SHAPES
    assert "SERVICE" in result.summary


@pytest.mark.parametrize(
    ("expected", "status"),
    [
        pytest.param(None, CheckStatus.NOT_CHECKED, id="no expectation: runs, never passes"),
        pytest.param(AtLeastOneSolution(), CheckStatus.PASSED, id="at least one"),
        pytest.param(ExactSolutions(("person",), ((GEROLD,),)), CheckStatus.PASSED, id="exact"),
        pytest.param(ExactSolutions(("person",), ()), CheckStatus.FAILED, id="exact, differs"),
    ],
)
async def test_competency_question_passes_or_fails_against_its_expected_result(
    expected: ExpectedAnswer | None, status: CheckStatus
) -> None:
    result = _only(await _run(questions=(_question(PERSONS_QUERY, expected),)))

    assert result.status is status
    assert result.solution_count == 1


async def test_ask_question_fails_on_the_wrong_answer() -> None:
    ask = f"PREFIX ex: <{FICTIONAL_NAMESPACE}> ASK {{ ex:gerold a ex:Monk }}"

    result = _only(await _run(questions=(_question(ask, BooleanAnswer(value=True)),)))

    assert result.status is CheckStatus.FAILED
    assert result.summary == "Expected true, got false."


@pytest.mark.parametrize(
    ("query", "expected", "reason"),
    [
        pytest.param("SELECT WHERE {", None, CannotRunReason.INVALID_QUERY, id="syntax"),
        pytest.param(
            "SELECT * WHERE { SERVICE <http://example.invalid/sparql> { ?s ?p ?o } }",
            None,
            CannotRunReason.INVALID_QUERY,
            id="federated: never call out",
        ),
        pytest.param(
            "SELECT * WHERE { ?s ?p ?o }", None, CannotRunReason.RESULT_TOO_LARGE, id="too many"
        ),
        pytest.param(
            PERSONS_QUERY,
            BooleanAnswer(value=True),
            CannotRunReason.INVALID_EXPECTED_RESULT,
            id="expectation does not fit",
        ),
    ],
)
async def test_competency_question_that_cannot_run_says_why(
    query: str, expected: ExpectedAnswer | None, reason: CannotRunReason
) -> None:
    limits = CheckLimits(
        maximum_input_triples=1_000,
        maximum_inferred_triples=10_000,
        maximum_run_seconds=60,
        maximum_query_solutions=5,
        maximum_findings_per_check=10,
        maximum_checks_per_run=1_000,
    )

    result = _only(await _run(questions=(_question(query, expected),), limits=limits))

    assert (result.status, result.cannot_run_reason) == (CheckStatus.CANNOT_RUN, reason)


async def test_one_bad_expected_term_stops_only_its_question_and_says_how_to_write_it() -> None:
    # TB1-02: a bare IRI in one question's expected rows; the other question still passes.
    bare = GEROLD.removeprefix("<").removesuffix(">")
    report = await _run(
        questions=(
            _question(PERSONS_QUERY, ExactSolutions(("person",), ((bare,),)), "bare"),
            _question(PERSONS_QUERY, ExactSolutions(("person",), ((GEROLD,),)), "written"),
        )
    )
    bad, good = report.results

    assert (bad.status, bad.cannot_run_reason) == (
        CheckStatus.CANNOT_RUN,
        CannotRunReason.INVALID_EXPECTED_RESULT,
    )
    assert "angle brackets" in bad.summary
    assert good.status is CheckStatus.PASSED


async def test_disjointness_violation_is_reported_with_the_axioms_involved() -> None:
    contradiction = RdfGraphSource("contradiction", CONTRADICTING_EXAMPLES_TURTLE.encode())

    report = await _run(model=(CORE, contradiction), consistency=True)
    consistency, unsatisfiable = report.results

    assert (consistency.check_id, consistency.status) == (CONSISTENCY_CHECK_ID, CheckStatus.FAILED)
    (finding,) = consistency.findings
    assert finding.rule == "cax-dw"
    assert finding.focus == f"<{FICTIONAL_NAMESPACE}hildegard>"
    involved = {triple.n_triples: triple.asserted for triple in finding.involved_triples}
    assert involved == {
        f"<{FICTIONAL_NAMESPACE}Monastery> <http://www.w3.org/2002/07/owl#disjointWith> "
        f"<{FICTIONAL_NAMESPACE}Person> .": True,
        f"<{FICTIONAL_NAMESPACE}hildegard> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
        f"<{FICTIONAL_NAMESPACE}Monastery> .": True,
        f"<{FICTIONAL_NAMESPACE}hildegard> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
        f"<{FICTIONAL_NAMESPACE}Person> .": False,
    }
    assert unsatisfiable.status is CheckStatus.PASSED


async def test_an_asserted_triple_about_a_blank_node_is_marked_asserted() -> None:
    """Spec: checks.md, Finding: the triples involved are "marked asserted or inferred". An
    anonymous monk that is also a monastery: its asserted type is asserted, whatever label the
    run gives the blank node, and the type the reasoner adds is inferred."""
    anonymous = CONTRADICTING_EXAMPLES_TURTLE.replace("ex:hildegard", "[]")
    report = await _run(
        model=(CORE, RdfGraphSource("anonymous", anonymous.encode())), consistency=True
    )
    consistency, _ = report.results

    (finding,) = consistency.findings
    assert finding.focus is not None
    assert finding.focus.startswith("_:")
    about_it = {
        triple.n_triples.removeprefix(f"{finding.focus} "): triple.asserted
        for triple in finding.involved_triples
        if triple.n_triples.startswith(f"{finding.focus} ")
    }
    assert about_it == {
        f"<http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{FICTIONAL_NAMESPACE}Monastery> .": True,
        f"<http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{FICTIONAL_NAMESPACE}Person> .": False,
    }


@pytest.mark.parametrize(
    ("turtle", "focus", "rule"),
    [
        (UNSATISFIABLE_CLASS_TURTLE, "MonasteryMonk", None),
        (INTERSECTION_CLASS_TURTLE, "MonasteryPerson", "subclass-of-disjoint-intersection"),
    ],
    ids=["under two disjoint classes", "equivalent to their intersection"],
)
async def test_class_under_two_disjoint_classes_is_unsatisfiable(
    turtle: str, focus: str, rule: str | None
) -> None:
    unsatisfiable_class = RdfGraphSource("unsatisfiable", turtle.encode())

    report = await _run(model=(CORE, unsatisfiable_class), consistency=True)
    consistency, unsatisfiable = report.results

    assert consistency.status is CheckStatus.PASSED
    assert unsatisfiable.check_id == UNSATISFIABLE_CLASSES_CHECK_ID
    assert unsatisfiable.status is CheckStatus.FAILED
    assert {finding.focus for finding in unsatisfiable.findings} == {
        f"<{FICTIONAL_NAMESPACE}{focus}>"
    }
    if rule is not None:
        assert {finding.rule for finding in unsatisfiable.findings} == {rule}


async def test_too_large_input_makes_every_check_cannot_run() -> None:
    tiny = CheckLimits(
        maximum_input_triples=5,
        maximum_inferred_triples=10_000,
        maximum_run_seconds=60,
        maximum_query_solutions=100,
        maximum_findings_per_check=10,
        maximum_checks_per_run=1_000,
    )

    report = await _run(
        shapes=(_shapes("labels", CLASS_LABEL_SHAPES_TURTLE, InferenceMode.NONE),),
        questions=(_question(PERSONS_QUERY, None),),
        consistency=True,
        limits=tiny,
    )

    assert [result.cannot_run_reason for result in report.results] == [
        CannotRunReason.INPUT_TOO_LARGE
    ] * 4
    assert report.status is CheckStatus.CANNOT_RUN


async def test_too_large_closure_stops_only_the_checks_that_need_inference() -> None:
    small_closure = CheckLimits(
        maximum_input_triples=1_000,
        maximum_inferred_triples=10,
        maximum_run_seconds=60,
        maximum_query_solutions=100,
        maximum_findings_per_check=10,
        maximum_checks_per_run=1_000,
    )

    report = await _run(
        shapes=(
            _shapes("as-written", CLASS_LABEL_SHAPES_TURTLE, InferenceMode.NONE),
            _shapes("with-inference", CLASS_LABEL_SHAPES_TURTLE, InferenceMode.OWL_2_RL),
        ),
        consistency=True,
        limits=small_closure,
    )
    consistency, unsatisfiable, as_written, with_inference = report.results

    assert as_written.status is CheckStatus.PASSED
    for result in (with_inference, consistency, unsatisfiable):
        assert result.cannot_run_reason is CannotRunReason.INFERENCE_TOO_LARGE


async def test_a_run_reasons_then_checks_consistency_then_shapes_then_questions() -> None:
    """F72: one pipeline, whatever order the request lists its checks in."""
    report = await _run(
        shapes=(_shapes("shapes", CLASS_LABEL_SHAPES_TURTLE, InferenceMode.OWL_2_RL),),
        questions=(_question(PERSONS_QUERY, None),),
        consistency=True,
    )

    assert [result.kind for result in report.results] == [
        CheckKind.CONSISTENCY,
        CheckKind.UNSATISFIABLE_CLASSES,
        CheckKind.SHAPES,
        CheckKind.COMPETENCY_QUESTION,
    ]
    assert report.inferred_triple_count is not None


async def test_checks_not_started_within_the_time_budget_cannot_run() -> None:
    # Each reading of the clock moves it 40 seconds on: the run sets its deadline at 0 + 60,
    # the first check starts at 40, the second finds the budget spent at 80. The questions
    # need no inference, so nothing else reads the clock.
    ticks = itertools.count(step=40)
    questions = tuple(
        CompetencyQuestionCheck(
            check_id=check_id,
            title=check_id,
            query=PERSONS_QUERY,
            expected=ExactSolutions(("person",), ()),
            inference=InferenceMode.NONE,
        )
        for check_id in ("first", "second")
    )

    report = await _run(questions=questions, clock=lambda: float(next(ticks)))
    first, second = report.results

    assert first.status is CheckStatus.PASSED
    assert second.cannot_run_reason is CannotRunReason.TIME_LIMIT_EXCEEDED


async def test_graph_that_does_not_parse_makes_every_check_cannot_run_naming_it() -> None:
    broken = RdfGraphSource(name="broken-module", turtle=b"this is not turtle")

    result = _only(await _run(model=(CORE, broken), questions=(_question(PERSONS_QUERY, None),)))

    assert result.cannot_run_reason is CannotRunReason.INVALID_INPUT
    assert "broken-module" in result.summary


async def test_the_full_artefact_holds_the_closure_as_ordinary_triples() -> None:
    """V14: an ontology release's full artefact is its asserted triples with the OWL 2 RL
    closure the checks reason on, without the triples that hold for everything."""
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        full = await engine.materialise(
            RdfGraphSource(
                name="core and examples", turtle=(CORE_TURTLE + EXAMPLES_TURTLE).encode()
            )
        )
    finally:
        await engine.stop()

    closure = Graph().parse(data=full.turtle, format="turtle")
    ex = Namespace(FICTIONAL_NAMESPACE)
    assert full.inferred_triple_count > full.asserted_triple_count
    assert (ex.gerold, RDF.type, ex.Person) in closure
    assert (None, RDF.type, OWL.Thing) not in closure
    assert "reasonable" in full.engine
