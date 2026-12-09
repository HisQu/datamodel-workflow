"""OWL 2 RL's property chain rule (prp-spo2) in the check engine's closure: a chain the data
model declares adds its property, a step may be an inverse, and what a chain adds is reasoned
on again. Fictional vocabulary and data only, shaped like a register whose entries are
parts of a vita."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.kernel.checks import RdfGraphSource, ReasoningProfile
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
@prefix d: <https://fictional.example/data/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
"""
MODEL: Final = RdfGraphSource(
    name="model",
    turtle=f"""{PREFIXES}
ex:hasPart a owl:ObjectProperty .
ex:hasEntry a owl:ObjectProperty ; rdfs:subPropertyOf ex:hasPart .
ex:partOf a owl:ObjectProperty ; owl:inverseOf ex:hasPart .
ex:source a owl:ObjectProperty .
ex:context a owl:ObjectProperty ; rdfs:subPropertyOf ex:about ;
    owl:propertyChainAxiom ( ex:source ex:partOf ) .
ex:siblingSource a owl:ObjectProperty ;
    owl:propertyChainAxiom ( ex:source [ owl:inverseOf ex:hasEntry ] ex:hasEntry ) .
""".encode(),
)
DATA: Final = RdfGraphSource(
    name="data",
    turtle=f"""{PREFIXES}
d:vita ex:hasEntry d:entry-1 , d:entry-2 .
d:mention ex:source d:entry-1 .
""".encode(),
)
DATA_IRI: Final = "https://fictional.example/data/"
MODEL_IRI: Final = "https://fictional.example/model#"


async def _derived_lines() -> list[str]:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        derived = await engine.derive((MODEL,), (DATA,), ())
    finally:
        await engine.stop()
    assert derived.problem is None
    return derived.n_triples.decode().splitlines()


def _triple(subject: str, predicate: str, object_: str) -> str:
    return f"<{DATA_IRI}{subject}> <{MODEL_IRI}{predicate}> <{DATA_IRI}{object_}> ."


async def test_a_chain_adds_its_property_over_inferred_steps() -> None:
    lines = await _derived_lines()

    # `ex:partOf` is never stated: it follows from `ex:hasEntry` by a sub-property and an
    # inverse, and the chain reads it from the closure.
    assert _triple("mention", "context", "vita") in lines


async def test_what_a_chain_adds_is_reasoned_on() -> None:
    lines = await _derived_lines()

    assert _triple("mention", "about", "vita") in lines


async def test_a_chain_step_may_be_an_inverse() -> None:
    lines = await _derived_lines()

    assert _triple("mention", "siblingSource", "entry-1") in lines
    assert _triple("mention", "siblingSource", "entry-2") in lines
