"""Derivation rules in the check contract (checks.md DR-1 to DR-3): a project's SPARQL
CONSTRUCT rules add to the OWL 2 RL closure, repeated until nothing is new; checks on the
closure see what they derive, checks on the recorded graph do not, and a rule that cannot run
is every closure check's `cannot_run`, naming the rule. Fictional vocabulary and data only:
a reading status derived from fictional decisions, shaped like an annotation project's."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.data import CheckLimits, EmbeddedCheckEngine
from dmw.kernel.checks import (
    CannotRunReason,
    CheckReport,
    CheckRequest,
    CheckStatus,
    DerivationRule,
    DerivedGraph,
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
@prefix d: <https://fictional.example/data/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
"""
MODEL: Final = RdfGraphSource(
    name="model",
    turtle=f"""{PREFIXES}
ex:Reading a owl:Class .
ex:Claim a owl:Class ; rdfs:subClassOf ex:Reading .
ex:Decision a owl:Class .
ex:accepts a owl:ObjectProperty .
ex:refuses a owl:ObjectProperty .
ex:status a owl:ObjectProperty .
""".encode(),
)
DATA: Final = RdfGraphSource(
    name="data",
    turtle=f"""{PREFIXES}
d:claim-1 a ex:Claim .
d:claim-2 a ex:Claim .
d:claim-3 a ex:Claim .
d:decision-a a ex:Decision ; ex:accepts d:claim-1 , d:claim-2 .
d:decision-b a ex:Decision ; ex:refuses d:claim-2 .
""".encode(),
)
STATUS_RULE: Final = DerivationRule(
    name="status",
    construct="""
PREFIX ex: <https://fictional.example/model#>
CONSTRUCT { ?reading ex:status ?status } WHERE {
  ?reading a ex:Reading .
  BIND (EXISTS { ?a ex:accepts ?reading } AS ?accepted)
  BIND (EXISTS { ?r ex:refuses ?reading } AS ?refused)
  BIND (IF(?accepted && ?refused, ex:contested,
        IF(?accepted, ex:validated, IF(?refused, ex:rejected, ex:candidate))) AS ?status)
}""",
)
"""It reads `ex:Reading`, which the data never states: only the closure has it."""
ONE_STATUS_SHAPES: Final = ShapesCheck(
    check_id="one-status",
    shapes=RdfGraphSource(
        name="one-status",
        turtle=f"""{PREFIXES}
ex:OneStatus a sh:NodeShape ;
    sh:targetClass ex:Claim ;
    sh:property [ sh:path ex:status ; sh:minCount 1 ; sh:maxCount 1 ;
                  sh:message "a claim has exactly one derived status" ] .
ex:StatusNotRecorded a sh:NodeShape ;
    sh:targetSubjectsOf ex:status ;
    sh:property [ sh:path ex:status ; sh:maxCount 0 ;
                  sh:message "data never record a status" ] .
""".encode(),
    ),
    inference=InferenceMode.OWL_2_RL,
    recorded_shapes=("https://fictional.example/model#StatusNotRecorded",),
)


def _engine() -> EmbeddedCheckEngine:
    return EmbeddedCheckEngine(
        LIMITS,
        shacl_engine=ENGINE_UNDER_TEST.engine,
        reasoning_profile=ReasoningProfile.OWL_2_RL,
        maximum_concurrent_runs=1,
    )


async def _run(
    rules: tuple[DerivationRule, ...],
    *,
    data: RdfGraphSource = DATA,
    shapes: tuple[ShapesCheck, ...] = (ONE_STATUS_SHAPES,),
) -> CheckReport:
    engine = _engine()
    engine.start()
    try:
        return await engine.run_checks(
            CheckRequest(
                model=(MODEL,),
                data=(data,),
                shapes_checks=shapes,
                competency_question_checks=(),
                run_consistency_checks=True,
                derivation_rules=rules,
            )
        )
    finally:
        await engine.stop()


async def _derive(
    rules: tuple[DerivationRule, ...], *, model: RdfGraphSource = MODEL
) -> DerivedGraph:
    engine = _engine()
    engine.start()
    try:
        return await engine.derive((model,), (DATA,), rules)
    finally:
        await engine.stop()


def _result(report: CheckReport, check_id: str) -> tuple[CheckStatus, list[str]]:
    result = next(r for r in report.results if r.check_id == check_id)
    return result.status, [finding.message for finding in result.findings]


async def test_shapes_on_the_closure_see_what_the_rules_derive() -> None:
    status, messages = _result(await _run((STATUS_RULE,)), "one-status")

    assert status is CheckStatus.PASSED, messages


async def test_without_the_rules_the_derived_status_is_missing() -> None:
    status, messages = _result(await _run(()), "one-status")

    assert status is CheckStatus.FAILED
    assert messages == ["a claim has exactly one derived status"] * 3


async def test_a_recorded_shape_judges_the_data_as_written() -> None:
    recorded = RdfGraphSource(
        name="data",
        turtle=DATA.turtle + b"\nd:claim-3 ex:status ex:validated .\n",
    )

    status, messages = _result(await _run((STATUS_RULE,), data=recorded), "one-status")

    # The recorded status is refused, and next to the derived one it makes two.
    assert status is CheckStatus.FAILED
    assert sorted(messages) == [
        "a claim has exactly one derived status",
        "data never record a status",
    ]


async def test_the_derived_graph_holds_what_follows_and_nothing_recorded() -> None:
    derived = await _derive((STATUS_RULE,))

    lines = derived.n_triples.decode().splitlines()
    status = sorted(line for line in lines if "#status>" in line)
    assert derived.problem is None
    assert status == [
        "<https://fictional.example/data/claim-1> <https://fictional.example/model#status> "
        "<https://fictional.example/model#validated> .",
        "<https://fictional.example/data/claim-2> <https://fictional.example/model#status> "
        "<https://fictional.example/model#contested> .",
        "<https://fictional.example/data/claim-3> <https://fictional.example/model#status> "
        "<https://fictional.example/model#candidate> .",
    ]
    assert (
        "<https://fictional.example/data/claim-1> "
        "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
        "<https://fictional.example/model#Reading> ."
    ) in lines
    assert not any("#accepts>" in line for line in lines)
    assert lines == sorted(lines)
    assert await _derive((STATUS_RULE,)) == derived


async def test_the_derived_graph_names_no_blank_node_from_the_model() -> None:
    # A class restriction makes every claim a member of an unnamed class. Nothing outside
    # this run can name that node, and its label changes with each parse, so the derived
    # graph leaves it out and stays the same from run to run.
    restricted = RdfGraphSource(
        name="model",
        turtle=MODEL.turtle
        + b"ex:Claim rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:status ;"
        + b" owl:someValuesFrom ex:Decision ] .\n",
    )

    derived = await _derive((STATUS_RULE,), model=restricted)

    assert derived.problem is None
    assert b"_:" not in derived.n_triples
    assert b"#status>" in derived.n_triples
    assert await _derive((STATUS_RULE,), model=restricted) == derived


async def test_the_derived_graph_is_canonical_n_triples() -> None:
    # Canonical N-Triples (RDF 1.1 N-Triples §4) writes a tab in a literal as `\t` and a
    # language tag in lower case, so equal graphs give equal bytes, as the asserted graph's.
    note_rule = DerivationRule(
        name="note",
        construct="""
PREFIX ex: <https://fictional.example/model#>
PREFIX d: <https://fictional.example/data/>
CONSTRUCT { d:claim-1 ex:note "first\\tline"@EN } WHERE { d:claim-1 a ex:Claim }""",
    )

    derived = await _derive((note_rule,))

    assert (
        b"<https://fictional.example/data/claim-1> <https://fictional.example/model#note> "
        b'"first\\tline"@en .'
    ) in derived.n_triples.splitlines()


async def test_rules_and_reasoning_repeat_until_nothing_is_new() -> None:
    # The second rule's output is typed ex:Claim, which the reasoning makes an ex:Reading in
    # the next round, which the status rule then reads.
    summary_rule = DerivationRule(
        name="summary",
        construct="""
PREFIX ex: <https://fictional.example/model#>
PREFIX d: <https://fictional.example/data/>
CONSTRUCT { d:summary a ex:Claim } WHERE { d:claim-1 ex:status ex:validated }""",
    )

    derived = await _derive((STATUS_RULE, summary_rule))

    assert (
        b"<https://fictional.example/data/summary> <https://fictional.example/model#status> "
        b"<https://fictional.example/model#candidate> ."
    ) in derived.n_triples


@pytest.mark.parametrize(
    ("construct", "said"),
    [
        ("SELECT * WHERE { ?s ?p ?o }", "is not a CONSTRUCT query"),
        (
            "INSERT DATA { <https://fictional.example/a> <https://fictional.example/b> 1 }",
            "is not a SPARQL CONSTRUCT query",
        ),
        (
            "CONSTRUCT { ?claim <https://fictional.example/model#note> [] } "
            "WHERE { ?claim a <https://fictional.example/model#Claim> }",
            "makes blank nodes",
        ),
        (
            "CONSTRUCT { ?s ?p ?o } WHERE { SERVICE <https://fictional.example/sparql> "
            "{ ?s ?p ?o } }",
            "SERVICE",
        ),
    ],
)
async def test_a_rule_that_cannot_run_is_each_closure_checks_result(
    construct: str, said: str
) -> None:
    broken = DerivationRule(name="broken-rule", construct=construct)
    recorded_only = ShapesCheck(
        check_id="recorded",
        shapes=ONE_STATUS_SHAPES.shapes,
        inference=InferenceMode.NONE,
    )

    report = await _run((STATUS_RULE, broken), shapes=(ONE_STATUS_SHAPES, recorded_only))

    for check_id in ("consistency", "one-status"):
        result = next(r for r in report.results if r.check_id == check_id)
        assert result.status is CheckStatus.CANNOT_RUN
        assert result.cannot_run_reason is CannotRunReason.INVALID_QUERY
        assert said in result.summary
        if said != "SERVICE":
            assert "broken-rule" in result.summary
    # The recorded graph needs no rule: its check still runs.
    assert _result(report, "recorded")[0] is CheckStatus.FAILED


async def test_a_rule_that_never_settles_cannot_run() -> None:
    counting = DerivationRule(
        name="counting",
        construct="""
PREFIX ex: <https://fictional.example/model#>
CONSTRUCT { ?claim ex:rank ?next } WHERE {
  ?claim a ex:Claim .
  { SELECT ?claim (COALESCE(MAX(?rank), 0) + 1 AS ?next)
    WHERE { ?claim a ex:Claim . OPTIONAL { ?claim ex:rank ?rank } } GROUP BY ?claim }
}""",
    )

    derived = await _derive((counting,))

    assert derived.n_triples == b""
    assert derived.problem is not None
    assert "rounds" in derived.problem


async def test_a_recorded_shape_the_graph_lacks_cannot_run() -> None:
    misnamed = ShapesCheck(
        check_id="misnamed",
        shapes=ONE_STATUS_SHAPES.shapes,
        inference=InferenceMode.OWL_2_RL,
        recorded_shapes=("https://fictional.example/model#NoSuchShape",),
    )

    report = await _run((STATUS_RULE,), shapes=(misnamed,))

    result = next(r for r in report.results if r.check_id == "misnamed")
    assert result.status is CheckStatus.CANNOT_RUN
    assert result.cannot_run_reason is CannotRunReason.INVALID_SHAPES
    assert "NoSuchShape" in result.summary
