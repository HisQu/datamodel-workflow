"""Held vocabularies in the check contract (`CheckRequest.held`; package held-imports, built
provisionally, awaiting acceptance): a vocabulary the data model holds because one of its
modules imports it is an input to reasoning and never a subject of the checks. Its axioms are
in every closure of the run and the consistency checks read them; no shape targets its nodes
and no question reads what it holds or entails alone, except by name in `HELD_GRAPH_IRI`. Its
closure is kept by the digest of its bytes. Fictional vocabularies only."""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.data.checks.dataset.embedded.engine import EmbeddedEngine
from dmw.data.checks.dataset.held_graphs import HeldVocabularyCache
from dmw.data.checks.outcomes import CheckCannotRun, RunBudget
from dmw.kernel.checks import (
    CONSISTENCY_CHECK_ID,
    HELD_GRAPH_IRI,
    BooleanAnswer,
    CannotRunReason,
    CheckReport,
    CheckRequest,
    CheckStatus,
    CompetencyQuestionCheck,
    ContextGraph,
    DerivationRule,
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
PARENTS_LABELLED: Final = f"""{PREFIXES}
ex:ParentsLabelled a sh:NodeShape ;
    sh:targetObjectsOf rdfs:subClassOf ;
    sh:property [ sh:path rdfs:label ; sh:minCount 1 ] .
"""
HELD_ONTOLOGIES_NAMED: Final = f"""{PREFIXES}
ex:ImportsHeld a sh:NodeShape ;
    sh:targetClass owl:Ontology ;
    sh:sparql [
        sh:message "{{$this}} imports {{?value}}, which nothing holds" ;
        sh:select '''
            SELECT $this ?value WHERE {{
                $this <http://www.w3.org/2002/07/owl#imports> ?value .
                FILTER NOT EXISTS {{ GRAPH <{HELD_GRAPH_IRI}> {{
                    ?value a <http://www.w3.org/2002/07/owl#Ontology> }} }}
            }}''' ;
    ] .
"""
TAG_WORK: Final = DerivationRule(
    name="tag work",
    construct="CONSTRUCT { ?work <https://fictional.example/model#tagged> true } "
    "WHERE { ?work a <https://fictional.example/reference#Work> }",
)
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
    held: tuple[RdfGraphSource, ...] = (HELD,),
    rules: tuple[DerivationRule, ...] = (),
    context: tuple[ContextGraph, ...] = (),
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
                held=held,
                derivation_rules=rules,
                context_graphs=context,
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


async def test_no_target_reaches_a_node_only_the_held_vocabulary_states() -> None:
    report = await _run(shapes=(_shapes("parents", PARENTS_LABELLED, InferenceMode.NONE),))

    # ex:Reaping's parent ref:Harvest is unlabelled, but it is the held vocabulary's term.
    (result,) = report.results
    assert result.status is CheckStatus.PASSED


async def test_what_the_rules_derive_from_the_held_vocabulary_alone_stays_its_own() -> None:
    report = await _run(
        rules=(TAG_WORK,),
        questions=(
            _ask("model", "ASK { ex:oneReaping ex:tagged true }", expected=True),
            _ask("held", "ASK { ref:oneWork ex:tagged true }", expected=False),
        ),
    )

    assert [result.status for result in report.results] == [CheckStatus.PASSED] * 2


async def test_a_query_may_name_the_held_graph_in_a_run_without_one() -> None:
    report = await _run(
        held=(), shapes=(_shapes("named", HELD_ONTOLOGIES_NAMED, InferenceMode.NONE),)
    )

    (result,) = report.results
    assert result.status is CheckStatus.FAILED
    assert [finding.focus for finding in result.findings] == [
        "<https://fictional.example/model#model>"
    ]


async def test_a_context_graph_may_not_take_the_held_graphs_name() -> None:
    impostor = ContextGraph(iri=HELD_GRAPH_IRI, sources=(HELD,))

    report = await _run(
        context=(impostor,), shapes=(_shapes("noted", WORK_NOTED, InferenceMode.NONE),)
    )

    (result,) = report.results
    assert result.status is CheckStatus.CANNOT_RUN
    assert result.cannot_run_reason is CannotRunReason.INVALID_INPUT
    assert "the held vocabularies'" in result.summary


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
    engine = EmbeddedEngine(ENGINE_UNDER_TEST.engine)
    budget = RunBudget(deadline=time.monotonic() + 60, clock=time.monotonic, maximum_run_seconds=60)

    first = cache.of(engine, (HELD,), (), LIMITS, budget)
    again = cache.of(
        engine, (RdfGraphSource(name="renamed", turtle=HELD.turtle),), (), LIMITS, budget
    )
    changed = cache.of(
        engine,
        (RdfGraphSource(name="held", turtle=HELD.turtle + b"ref:Idle a owl:Class .\n"),),
        (),
        LIMITS,
        budget,
    )
    with_rules = cache.of(engine, (HELD,), (TAG_WORK,), LIMITS, budget)

    assert first is not None
    assert again is first
    assert changed is not first
    assert with_rules is not first
    assert cache.of(engine, (), (), LIMITS, budget) is None


async def test_a_kept_held_vocabulary_is_checked_against_the_asking_runs_limits() -> None:
    """Spec: `HeldVocabularyCache.of` raises `CheckCannotRun` "as a run would for ... a closure
    beyond the limits": a set kept under generous limits still passes no run whose limits it
    breaks."""
    cache = HeldVocabularyCache()
    engine = EmbeddedEngine(ENGINE_UNDER_TEST.engine)
    budget = RunBudget(deadline=time.monotonic() + 60, clock=time.monotonic, maximum_run_seconds=60)
    tight = replace(LIMITS, maximum_inferred_triples=1)

    assert cache.of(engine, (HELD,), (), LIMITS, budget) is not None
    with pytest.raises(CheckCannotRun) as refused:
        cache.of(engine, (HELD,), (), tight, budget)

    assert refused.value.reason is CannotRunReason.INFERENCE_TOO_LARGE
