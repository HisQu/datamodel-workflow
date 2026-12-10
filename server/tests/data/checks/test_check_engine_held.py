"""Held vocabularies in the check contract (`CheckRequest.held`; package held-imports, built
provisionally, awaiting acceptance): a vocabulary the data model holds because one of its
modules imports it is an input to reasoning and never a subject of the checks. Its axioms are
in every closure of the run and the consistency checks read them; no shape targets its nodes
and no question reads what it holds or entails alone, except by name in `HELD_GRAPH_IRI`. Its
closure is kept by the digest of its bytes. Fictional vocabularies only."""

from __future__ import annotations

import time
from typing import Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.data.checks.held_graphs import HeldVocabularyCache
from dmw.data.checks.outcomes import RunBudget
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    HELD_GRAPH_IRI,
    BooleanAnswer,
    CheckReport,
    CheckRequest,
    CheckStatus,
    CompetencyQuestionCheck,
    InferenceMode,
    RdfGraphSource,
    ReasoningProfile,
    ShapesCheck,
)
from tests.data.shacl_engines import ENGINE_UNDER_TEST

pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("every_shacl_engine")]

LIMITS: Final = CheckLimits(
    maximum_input_triples=200,
    maximum_inferred_triples=10_000,
    maximum_run_seconds=60,
    maximum_query_solutions=100,
    maximum_findings_per_check=10,
    maximum_checks_per_run=1_000,
)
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
ex:model a owl:Ontology ; owl:imports ref:vocabulary .
ex:Reaping a owl:Class ; rdfs:label "reaping" ; rdfs:subClassOf ref:Harvest .
ex:oneReaping a ex:Reaping .
""".encode(),
)
HELD: Final = RdfGraphSource(
    name="held",
    turtle=f"""{PREFIXES}
ref:vocabulary a owl:Ontology .
ref:Work a owl:Class ; owl:disjointWith ref:Rest .
ref:Harvest a owl:Class ; rdfs:subClassOf ref:Work .
ref:Rest a owl:Class .
ref:oneWork a ref:Work .
""".encode(),
)
LABELLED_CLASSES: Final = f"""{PREFIXES}
ex:Labelled a sh:NodeShape ;
    sh:targetClass owl:Class ;
    sh:property [ sh:path rdfs:label ; sh:minCount 1 ] .
"""
WORK_NOTED: Final = f"""{PREFIXES}
ex:WorkNoted a sh:NodeShape ;
    sh:targetClass ref:Work ;
    sh:property [ sh:path ex:note ; sh:minCount 1 ] .
"""


async def _run(
    *,
    model: tuple[RdfGraphSource, ...] = (MODEL,),
    shapes: tuple[ShapesCheck, ...] = (),
    questions: tuple[CompetencyQuestionCheck, ...] = (),
    consistency: bool = False,
) -> CheckReport:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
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
                held=(HELD,),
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


def _ask(check_id: str, query: str, *, expected: bool) -> CompetencyQuestionCheck:
    return CompetencyQuestionCheck(
        check_id=check_id,
        title=check_id,
        query=f"PREFIX ex: <https://fictional.example/model#> "
        f"PREFIX ref: <https://fictional.example/reference#> {query}",
        expected=BooleanAnswer(value=expected),
        inference=InferenceMode.OWL_2_RL,
    )


async def test_shapes_never_target_what_the_held_vocabulary_holds_or_entails_alone() -> None:
    report = await _run(
        shapes=tuple(
            _shapes(f"labelled-{inference.value}", LABELLED_CLASSES, inference)
            for inference in InferenceMode
        )
    )

    # ref:Work, ref:Harvest and ref:Rest have no label, but only ex:Reaping is the model's.
    assert [result.status for result in report.results] == [CheckStatus.PASSED] * len(InferenceMode)


async def test_the_closure_reasons_on_the_held_axioms_and_checks_only_the_model() -> None:
    report = await _run(shapes=(_shapes("noted", WORK_NOTED, InferenceMode.OWL_2_RL),))

    (result,) = report.results
    # ex:oneReaping is a ref:Work through the held hierarchy; ref:oneWork is the held file's.
    assert result.status is CheckStatus.FAILED
    assert [finding.focus for finding in result.findings] == [
        "<https://fictional.example/model#oneReaping>"
    ]


async def test_questions_read_the_held_vocabulary_only_by_name() -> None:
    report = await _run(
        questions=(
            _ask("entailed with the model", "ASK { ex:oneReaping a ref:Work }", expected=True),
            _ask("the held file's own", "ASK { ref:oneWork a ref:Work }", expected=False),
            _ask(
                "by name",
                f"ASK {{ GRAPH <{HELD_GRAPH_IRI}> {{ ref:oneWork a ref:Work }} }}",
                expected=True,
            ),
        )
    )

    assert [result.status for result in report.results] == [CheckStatus.PASSED] * 3


async def test_the_consistency_checks_read_the_held_axioms() -> None:
    contradiction = RdfGraphSource(
        name="contradiction",
        turtle=f"{PREFIXES}\nex:oneReaping a ref:Rest .\n".encode(),
    )

    report = await _run(model=(MODEL, contradiction), consistency=True)

    consistency = next(r for r in report.results if r.check_id == CONSISTENCY_CHECK_ID)
    assert consistency.status is CheckStatus.FAILED


async def test_a_held_vocabulary_is_reasoned_on_once_for_the_same_bytes() -> None:
    cache = HeldVocabularyCache()
    budget = RunBudget(deadline=time.monotonic() + 60, clock=time.monotonic, maximum_run_seconds=60)

    first = cache.of((HELD,), LIMITS, budget)
    again = cache.of((RdfGraphSource(name="renamed", turtle=HELD.turtle),), LIMITS, budget)
    changed = cache.of(
        (RdfGraphSource(name="held", turtle=HELD.turtle + b"ref:Idle a owl:Class .\n"),),
        LIMITS,
        budget,
    )

    assert first is not None
    assert again is first
    assert changed is not first
    assert cache.of((), LIMITS, budget) is None
