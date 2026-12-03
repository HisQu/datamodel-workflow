"""The DMW library's ontology quality profile (TG #1): labels, definitions, languages, IRIs and
deprecation hygiene of a model's own terms. DMW's process ontology 1.0.0 meets all of it; a
fictional ontology with one fault per rule trips each rule, so no rule passes by never
firing (X-05); another vocabulary's terms are left to it."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.data import build_check_engine
from dmw.kernel.checks import (
    CheckRequest,
    CheckStatus,
    FindingSeverity,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from tests.content.conftest import settings_for

if TYPE_CHECKING:
    from dmw.kernel.checks import CheckResult

SERVER: Final = Path(__file__).resolve().parents[2]
PROFILE: Final = (
    SERVER / "seed" / "library" / "items" / "shapes" / "ontology-quality.ttl"
).read_bytes()
PROCESS_ONTOLOGY: Final = (
    SERVER / "src" / "dmw" / "content" / "process" / "graph" / "dmw-process.ttl"
)
FAULTY: Final = b"""
@prefix ex: <http://example.invalid/quality#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

<http://example.invalid/quality> a owl:Ontology .
ex:Unlabelled a owl:Class ; skos:definition "A fictional class without a label."@en .
ex:TwoLabels a owl:Class ; rdfs:label "Abbey"@en , "Monastery"@en ;
    skos:definition "A fictional class with two English labels."@en .
ex:Undefined a owl:Class ; rdfs:label "Undefined"@en .
ex:Abbey a owl:Class ; rdfs:label "Abbey"@en ; skos:definition "A fictional abbey."@en .
ex:Spaced a owl:Class ; rdfs:label " Spaced"@en ; skos:definition "A fictional class."@en .
ex:Untagged a owl:Class ; rdfs:label "Untagged" ; skos:definition "A fictional class."@en .
ex:Old a owl:Class ; rdfs:label "Old"@en ; owl:deprecated true .
ex:Child a owl:Class ; rdfs:label "Child"@en ; rdfs:subClassOf ex:Old ;
    skos:definition "A fictional class under a deprecated one."@en .
<http://example.invalid/elsewhere#Stray> a owl:Class ; rdfs:label "Stray"@en ;
    rdfs:isDefinedBy <http://example.invalid/quality> ;
    skos:definition "A fictional term outside its ontology's namespace."@en .
<http://example.invalid/foreign#Bare> a owl:Class .
"""
VIOLATIONS: Final = frozenset({"QP-1", "QP-2"})


def _check(*model: RdfGraphSource) -> CheckResult:
    profile = ShapesCheck(
        check_id="ontology-quality",
        shapes=RdfGraphSource(name="ontology-quality", turtle=PROFILE),
        inference=read_rdf_item_header(PROFILE).inference or InferenceMode.NONE,
    )

    async def run() -> CheckResult:
        engine.start()
        try:
            report = await engine.run_checks(
                CheckRequest(
                    model=model,
                    data=(),
                    shapes_checks=(profile,),
                    competency_question_checks=(),
                    run_consistency_checks=False,
                )
            )
        finally:
            await engine.stop()
        (result,) = report.results
        return result

    with tempfile.TemporaryDirectory() as folder:
        engine = build_check_engine(settings_for(Path(folder)).data.checks)
        return asyncio.run(run())


def _rule(message: str) -> str:
    return message.split(":", 1)[0]


def test_dmws_process_ontology_meets_the_whole_profile() -> None:
    # Spec: TG #1 on DMW's own process ontology 1.0.0 ("built as if through DMW").
    result = _check(RdfGraphSource(name="dmw-process", turtle=PROCESS_ONTOLOGY.read_bytes()))

    assert result.status is CheckStatus.PASSED
    assert [finding.message for finding in result.findings] == []


@pytest.mark.parametrize("rule", [f"QP-{number}" for number in range(1, 13)])
def test_each_rule_fires_on_its_fault(rule: str) -> None:
    # Spec: X-05: a shape that never fires would look like a pass; QP-1 and QP-2 block.
    result = _check(RdfGraphSource(name="faulty", turtle=FAULTY))

    severities = {finding.severity for finding in result.findings if _rule(finding.message) == rule}
    expected = FindingSeverity.VIOLATION if rule in VIOLATIONS else FindingSeverity.WARNING
    assert severities == {expected}


def test_another_vocabularys_terms_are_left_to_it() -> None:
    # Spec: TG #1: report the model's own terms; an unrelated vocabulary is not the model's.
    result = _check(RdfGraphSource(name="faulty", turtle=FAULTY))

    assert all(
        finding.focus != "<http://example.invalid/foreign#Bare>" for finding in result.findings
    )


def test_a_finding_names_what_to_change() -> None:
    # Spec: Johannes, 3 Dec 12:05: a finding that names only its rule "is not actionable"; a
    # shared label names the other term, so the reviewer knows which two to tell apart.
    result = _check(RdfGraphSource(name="faulty", turtle=FAULTY))

    (shared,) = (
        finding.message
        for finding in result.findings
        if _rule(finding.message) == "QP-4"
        and finding.focus == "<http://example.invalid/quality#Abbey>"
    )
    assert "http://example.invalid/quality#TwoLabels" in shared
    assert "{?value}" not in shared
