"""OWL 2 DL checks on the NRESE engine (ADR-0049 decision 7; design.md §7, the DL-safe input):
the ontology as read, its model and held sources, is classified; its data never is.

Opt-in like the contract tests: DMW_TEST_NRESE_ROOT names a disposable NRESE server; fictional
data only.
"""

from __future__ import annotations

import os
import time
from typing import TYPE_CHECKING, Final

import pytest

import dmw.data.checks.engine as engine_module
from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.data.checks.dataset.nrese.engine import NreseEngine
from dmw.data.checks.outcomes import RunBudget
from dmw.data.nrese.client import NreseClient
from dmw.kernel.checks import (
    DL_CONSISTENCY_CHECK_ID,
    DL_UNSATISFIABLE_CLASSES_CHECK_ID,
    CheckRequest,
    CheckStatus,
    ClassifiedOntology,
    RdfGraphSource,
    ReasoningProfile,
)
from dmw.kernel.config import ShaclEngineName

if TYPE_CHECKING:
    from dmw.kernel.checks import CheckReport

ROOT: Final = os.environ.get("DMW_TEST_NRESE_ROOT")
PREFIXES: Final = """
@prefix ex: <https://fictional.example/model#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""
MODEL: Final = RdfGraphSource(
    name="model",
    turtle=f"""{PREFIXES}
ex:Cat a owl:Class . ex:Dog a owl:Class . ex:CatDog a owl:Class .
ex:Cat owl:disjointWith ex:Dog .
ex:CatDog rdfs:subClassOf ex:Cat, ex:Dog .
""".encode(),
)
HELD: Final = RdfGraphSource(
    name="held vocabulary",
    turtle=f"""{PREFIXES}
ex:owns a owl:ObjectProperty .
ex:Owner a owl:Class ; rdfs:subClassOf [ a owl:Restriction ;
    owl:onProperty ex:owns ; owl:someValuesFrom ex:CatDog ] .
""".encode(),
)
DATA: Final = RdfGraphSource(
    name="data",
    turtle=f"{PREFIXES}<https://fictional.example/data/felix> a ex:CatDog .\n".encode(),
)

pytestmark = pytest.mark.skipif(
    not ROOT, reason="Set DMW_TEST_NRESE_ROOT to a disposable NRESE server of the pinned commit"
)


def _nrese() -> NreseEngine:
    assert ROOT is not None
    client = NreseClient(ROOT, token=None, response_limit_bytes=16 * 1024 * 1024)
    return NreseEngine(client, build=client.build(30.0).version, query_timeout_ms=60_000)


def test_a_class_below_a_blank_restriction_on_an_unsatisfiable_class_is_unsatisfiable() -> None:
    """The run's lines go to the classifier as they are, blank class expressions included."""
    budget = RunBudget(deadline=time.monotonic() + 60, clock=time.monotonic, maximum_run_seconds=60)
    run = _nrese().open_run(budget)
    try:
        run.load("urn:example:ontology", MODEL)
        run.load("urn:example:ontology", HELD)
        answer = run.classify(("urn:example:ontology",))
    finally:
        run.close()
    assert (answer.consistent, answer.complete) == (True, True)
    assert sorted(answer.unsatisfiable) == [
        "https://fictional.example/model#CatDog",
        "https://fictional.example/model#Owner",
    ]


@pytest.mark.asyncio
async def test_the_dl_checks_read_the_model_and_held_never_the_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The data would make the ontology inconsistent (felix is a CatDog); it is not classified,
    so consistency passes for the ontology as read, and the result says what that was."""
    nrese = _nrese()
    monkeypatch.setattr(engine_module, "EmbeddedEngine", lambda _shacl: nrese)
    engine = EmbeddedCheckEngine(
        CheckLimits(
            maximum_input_triples=200,
            maximum_inferred_triples=10_000,
            maximum_run_seconds=60,
            maximum_query_solutions=100,
            maximum_findings_per_check=10,
            maximum_checks_per_run=100,
        ),
        shacl_engine=ShaclEngineName.PYSHACL_RDFLIB,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        report: CheckReport = await engine.classify(
            CheckRequest(
                model=(MODEL,),
                data=(DATA,),
                shapes_checks=(),
                competency_question_checks=(),
                run_consistency_checks=True,
                held=(HELD,),
            )
        )
    finally:
        await engine.stop()
    consistency, classes = report.results
    assert (consistency.check_id, consistency.status) == (
        DL_CONSISTENCY_CHECK_ID,
        CheckStatus.PASSED,
    )
    assert (classes.check_id, classes.status) == (
        DL_UNSATISFIABLE_CLASSES_CHECK_ID,
        CheckStatus.FAILED,
    )
    assert {finding.focus for finding in classes.findings} == {
        "<https://fictional.example/model#CatDog>",
        "<https://fictional.example/model#Owner>",
    }
    assert consistency.classified == ClassifiedOntology(sources=("model", "held vocabulary"))
