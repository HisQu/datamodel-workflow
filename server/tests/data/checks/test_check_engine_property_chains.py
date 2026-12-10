"""OWL 2 RL's property chain rule (prp-spo2) in the check engine's closure: a chain the data
model declares adds its property, a step may be an inverse, what a chain adds is reasoned on
again, a recursive chain settles over a long path, and a chain list that loops is skipped.
Fictional vocabulary and data only, shaped like a register whose entries are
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


async def _derived_lines(model: RdfGraphSource = MODEL, data: RdfGraphSource = DATA) -> list[str]:
    engine = EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )
    engine.start()
    try:
        derived = await engine.derive((model,), (data,), ())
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


async def test_a_recursive_chain_settles_over_a_path_longer_than_the_rounds() -> None:
    """Ancestors over twelve generations: more steps than the closure's rounds of reasoning
    (`MAXIMUM_DERIVATION_ROUNDS`), so the chain settles within a round."""
    model = RdfGraphSource(
        name="model",
        turtle=f"""{PREFIXES}
ex:parent a owl:ObjectProperty ; rdfs:subPropertyOf ex:ancestor .
ex:ancestor a owl:ObjectProperty ; owl:propertyChainAxiom ( ex:ancestor ex:parent ) .
""".encode(),
    )
    generations = "\n".join(f"d:person-{n} ex:parent d:person-{n + 1} ." for n in range(12))
    data = RdfGraphSource(name="data", turtle=f"{PREFIXES}\n{generations}\n".encode())

    lines = await _derived_lines(model, data)

    assert _triple("person-0", "ancestor", "person-12") in lines
    assert sum("#ancestor>" in line for line in lines) == 13 * 12 // 2, (
        "one for every pair of the thirteen persons, each older than the other"
    )


async def test_a_chain_list_that_loops_is_skipped_and_the_other_chains_still_apply() -> None:
    model = RdfGraphSource(
        name="model",
        turtle=MODEL.turtle
        + f"""{PREFIXES}
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
ex:looping a owl:ObjectProperty ; owl:propertyChainAxiom ex:loop .
ex:loop rdf:first ex:source ; rdf:rest ex:loop .
""".encode(),
    )

    lines = await _derived_lines(model)

    assert _triple("mention", "context", "vita") in lines
    assert not any("#looping>" in line for line in lines)
