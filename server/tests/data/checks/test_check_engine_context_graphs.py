"""Context graphs in the check contract (checks.md TA-2): checks read them with
`GRAPH <iri>`, but no shape targets their nodes, no plain pattern matches them, and the
OWL 2 RL closure leaves them out. Fictional vocabularies only."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.kernel.checks import (
    BooleanAnswer,
    CannotRunReason,
    CheckReport,
    CheckRequest,
    CheckStatus,
    CompetencyQuestionCheck,
    ContextGraph,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from tests.data.shacl_engines import ENGINE_UNDER_TEST

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("every_shacl_engine")]

LIMITS: Final = CheckLimits(
    maximum_input_triples=40,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=100,
    maximum_findings_per_check=10,
    maximum_checks_per_run=1_000,
)
CONTEXT_IRI: Final = "urn:dmw:check-graph:fictional-reference"
PREFIXES: Final = """
@prefix ex: <https://fictional.example/model#> .
@prefix ref: <https://fictional.example/reference#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
"""
MODEL: Final = RdfGraphSource(
    name="model",
    turtle=f"""{PREFIXES}
ex:Harvest a owl:Class ; ex:trigger "harv." .
ex:Feast a owl:Class ; ex:trigger "fest." .
ex:oneHarvest a ex:Harvest .
""".encode(),
)
REFERENCE: Final = ContextGraph(
    iri=CONTEXT_IRI,
    sources=(
        RdfGraphSource(
            name="reference",
            turtle=f"""{PREFIXES}
ref:Ernte a owl:Class ; ex:trigger "harv." ; rdfs:subClassOf ref:Arbeit .
ref:Arbeit a owl:Class .
ex:Harvest rdfs:subClassOf ref:Arbeit .
""".encode(),
        ),
    ),
)
SHARED_TRIGGER_SHAPES: Final = f"""{PREFIXES}
ex:SharedTrigger a sh:NodeShape ;
    sh:targetClass owl:Class ;
    sh:sparql [
        sh:message "{{$this}} shares a trigger with {{?concept}}" ;
        sh:select '''
            SELECT $this ?concept WHERE {{
                $this <https://fictional.example/model#trigger> ?form .
                GRAPH <{CONTEXT_IRI}> {{
                    ?concept <https://fictional.example/model#trigger> ?form .
                }}
            }}''' ;
    ] .
"""
TRIGGER_REQUIRED_SHAPES: Final = f"""{PREFIXES}
ex:TriggerRequired a sh:NodeShape ;
    sh:targetClass owl:Class ;
    sh:property [ sh:path ex:trigger ; sh:minCount 1 ] .
"""
NO_PARENT_SHAPES: Final = f"""{PREFIXES}
ex:NoParent a sh:NodeShape ;
    sh:targetClass owl:Class ;
    sh:property [ sh:path rdfs:subClassOf ; sh:maxCount 0 ] .
"""
WORK_INSTANCES_SHAPES: Final = f"""{PREFIXES}
ex:NoWork a sh:NodeShape ;
    sh:targetClass ref:Arbeit ;
    sh:property [ sh:path ex:trigger ; sh:minCount 1 ] .
"""


async def _run(
    *,
    shapes: tuple[ShapesCheck, ...] = (),
    questions: tuple[CompetencyQuestionCheck, ...] = (),
    context: tuple[ContextGraph, ...] = (REFERENCE,),
    limits: CheckLimits = LIMITS,
) -> CheckReport:
    engine = EmbeddedCheckEngine(
        limits,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        return await engine.run_checks(
            CheckRequest(
                model=(MODEL,),
                data=(),
                shapes_checks=shapes,
                competency_question_checks=questions,
                run_consistency_checks=False,
                context_graphs=context,
            )
        )
    finally:
        await engine.stop()


def _shapes(
    check_id: str, turtle: str, inference: InferenceMode = InferenceMode.NONE
) -> ShapesCheck:
    return ShapesCheck(
        check_id=check_id,
        shapes=RdfGraphSource(name=check_id, turtle=turtle.encode()),
        inference=inference,
    )


def _ask(check_id: str, query: str, *, expected: bool) -> CompetencyQuestionCheck:
    return CompetencyQuestionCheck(
        check_id=check_id,
        title=check_id,
        query=query,
        expected=BooleanAnswer(value=expected),
        inference=InferenceMode.NONE,
    )


async def test_a_sparql_constraint_reads_the_context_graph_by_name() -> None:
    report = await _run(shapes=(_shapes("shared", SHARED_TRIGGER_SHAPES),))

    (result,) = report.results
    assert result.status is CheckStatus.FAILED
    (finding,) = result.findings
    assert finding.focus == "<https://fictional.example/model#Harvest>"
    assert "https://fictional.example/reference#Ernte" in finding.message


async def test_shapes_never_target_the_context_graph_and_plain_patterns_never_match_it() -> None:
    report = await _run(
        shapes=(
            _shapes("trigger", TRIGGER_REQUIRED_SHAPES),
            _shapes("no-parent", NO_PARENT_SHAPES),
        )
    )

    trigger, no_parent = report.results
    # ref:Arbeit has no trigger but is no target; ex:Harvest's parent is only in the context.
    assert trigger.status is CheckStatus.PASSED
    assert no_parent.status is CheckStatus.PASSED
    assert report.asserted_triple_count == 5


async def test_the_closure_leaves_the_context_graph_out() -> None:
    report = await _run(shapes=(_shapes("work", WORK_INSTANCES_SHAPES, InferenceMode.OWL_2_RL),))

    (result,) = report.results
    # Had the context's subclass axiom entered the closure, ex:oneHarvest would be a ref:Arbeit
    # without a trigger.
    assert result.status is CheckStatus.PASSED


async def test_competency_questions_read_context_graphs_only_by_name() -> None:
    report = await _run(
        questions=(
            _ask(
                "named",
                f"ASK {{ GRAPH <{CONTEXT_IRI}> "
                "{ <https://fictional.example/reference#Ernte> ?p ?o } }",
                expected=True,
            ),
            _ask(
                "plain",
                "ASK { <https://fictional.example/reference#Ernte> ?p ?o }",
                expected=False,
            ),
        )
    )

    assert [result.status for result in report.results] == [CheckStatus.PASSED] * 2


async def test_context_graphs_count_towards_the_input_limit() -> None:
    limits = CheckLimits(
        maximum_input_triples=6,
        maximum_inferred_triples=10_000,
        maximum_run_seconds=60,
        maximum_query_solutions=100,
        maximum_findings_per_check=10,
        maximum_checks_per_run=1_000,
    )

    report = await _run(shapes=(_shapes("shared", SHARED_TRIGGER_SHAPES),), limits=limits)

    (result,) = report.results
    assert result.status is CheckStatus.CANNOT_RUN
    assert result.cannot_run_reason is CannotRunReason.INPUT_TOO_LARGE


async def test_a_context_graph_that_could_not_be_built_stops_every_check() -> None:
    unreadable = ContextGraph(iri=CONTEXT_IRI, sources=(), problem="the artifact has no Turtle")

    report = await _run(shapes=(_shapes("shared", SHARED_TRIGGER_SHAPES),), context=(unreadable,))

    (result,) = report.results
    assert result.status is CheckStatus.CANNOT_RUN
    assert result.cannot_run_reason is CannotRunReason.INVALID_INPUT
    assert "the artifact has no Turtle" in result.summary


async def test_a_context_graph_that_does_not_parse_stops_every_check() -> None:
    broken = ContextGraph(
        iri=CONTEXT_IRI,
        sources=(RdfGraphSource(name="broken reference", turtle=b"ref:Ernte a"),),
    )

    report = await _run(shapes=(_shapes("shared", SHARED_TRIGGER_SHAPES),), context=(broken,))

    (result,) = report.results
    assert result.status is CheckStatus.CANNOT_RUN
    assert result.cannot_run_reason is CannotRunReason.INVALID_INPUT
    assert "broken reference" in result.summary
