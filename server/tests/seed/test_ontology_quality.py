"""The DMW library's ontology quality profile (TG #1): labels, definitions, languages, IRIs and
deprecation hygiene of a model's own terms, and the imports it does not hold (QP-13, package
ontology-imports). DMW's process ontology meets all of it but QP-13, which names the two
ontologies it imports while they are not held beside it; a fictional ontology with one fault
per rule trips each rule, so no rule passes by never firing (X-05); another vocabulary's terms
are left to it."""

from __future__ import annotations

import asyncio
import dataclasses
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import CheckedItemFile, version_checks
from dmw.content.project.item_contents import CheckedGraph
from dmw.content.project.item_kinds import ProjectItemKind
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
from dmw.kernel.dmw_terms import DMW_TERMS_VOCABULARY_NAME
from dmw.kernel.ids import ItemId
from tests.content.conftest import settings_for
from tests.seed.seed_checks import checked_items, pinned_repositories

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

<http://example.invalid/quality> a owl:Ontology ;
    owl:imports <http://example.invalid/missing> , <http://example.invalid/held> ,
        <http://example.invalid/versioned/2.0> .
<http://example.invalid/held> a owl:Ontology .
<http://example.invalid/versioned> a owl:Ontology ;
    owl:versionIRI <http://example.invalid/versioned/2.0> .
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
ORDINARY: Final = b"""# dmw-ontology-module/1
# item_id: 01a15806-d722-75c5-a78e-28ba8305c95a
# name: Fictional harbour
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix ex: <http://example.invalid/harbour#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

<http://example.invalid/harbour> a owl:Ontology ;
    dcterms:title "Fictional harbour"@en ;
    dcterms:license <https://creativecommons.org/licenses/by/4.0/> ;
    owl:versionIRI <http://example.invalid/harbour/1.0.0> .

ex:Berth a owl:Class ;
    rdfs:label "berth"@en ;
    skos:definition "A fictional place where a ship ties up."@en .
"""


def _quality_profile() -> ShapesCheck:
    return ShapesCheck(
        check_id="ontology-quality",
        shapes=RdfGraphSource(name="ontology-quality", turtle=PROFILE),
        inference=read_rdf_item_header(PROFILE).inference or InferenceMode.NONE,
    )


def _run_quality(request: CheckRequest) -> CheckResult:
    narrow = dataclasses.replace(
        request,
        shapes_checks=(_quality_profile(),),
        competency_question_checks=(),
        test_data_checks=(),
        run_consistency_checks=False,
    )

    async def run() -> CheckResult:
        engine.start()
        try:
            report = await engine.run_checks(narrow)
        finally:
            await engine.stop()
        (result,) = report.results
        return result

    with tempfile.TemporaryDirectory() as folder:
        engine = build_check_engine(settings_for(Path(folder)).data.checks)
        return asyncio.run(run())


def _check(*model: RdfGraphSource) -> CheckResult:
    return _run_quality(
        CheckRequest(
            model=model,
            data=(),
            shapes_checks=(),
            competency_question_checks=(),
            run_consistency_checks=False,
        )
    )


def _unheld(iri: str) -> str:
    return (
        f"QP-13: the project does not hold {iri}, which this ontology imports, so the checks "
        "ran without its terms and axioms; add it as an ontology module."
    )


def _rule(message: str) -> str:
    return message.split(":", 1)[0]


def test_dmws_process_ontology_meets_the_profile_but_names_its_unheld_imports() -> None:
    # Spec: TG #1 on DMW's own process ontology ("built as if through DMW"); alone, without
    # PROV-O, P-Plan and SKOS beside it, QP-13 warns of each, and nothing else is found.
    result = _check(RdfGraphSource(name="dmw-process", turtle=PROCESS_ONTOLOGY.read_bytes()))

    assert result.status is CheckStatus.PASSED
    assert sorted((finding.message, finding.severity) for finding in result.findings) == [
        (_unheld("http://purl.org/net/p-plan#"), FindingSeverity.WARNING),
        (_unheld("http://www.w3.org/2004/02/skos/core"), FindingSeverity.WARNING),
        (_unheld("http://www.w3.org/ns/prov-o#"), FindingSeverity.WARNING),
    ]


@pytest.mark.parametrize("rule", [f"QP-{number}" for number in range(1, 14)])
def test_each_rule_fires_on_its_fault(rule: str) -> None:
    # Spec: X-05: a shape that never fires would look like a pass; QP-1 and QP-2 block.
    result = _check(RdfGraphSource(name="faulty", turtle=FAULTY))

    severities = {finding.severity for finding in result.findings if _rule(finding.message) == rule}
    expected = FindingSeverity.VIOLATION if rule in VIOLATIONS else FindingSeverity.WARNING
    assert severities == {expected}


def test_an_import_counts_as_held_by_its_ontology_iri_or_version_iri() -> None:
    # Spec: QP-13; OWL 2 Structural Specification, section 3.4: an import names either IRI.
    result = _check(RdfGraphSource(name="faulty", turtle=FAULTY))

    assert [f.message for f in result.findings if _rule(f.message) == "QP-13"] == [
        _unheld("http://example.invalid/missing")
    ]


def test_an_imported_ontologys_header_is_left_to_it() -> None:
    # Spec: the orchestrator's decisions of 10 Dec (package ontology-imports): an ontology the
    # model imports is another team's vocabulary, judged in its own project (ODK and ROBOT
    # report on the edit file, not its imports); its header, which names no title, licence or
    # version, is no finding here. One is imported by its version IRI, which section 3.4
    # allows (Sol review of 10 Dec).
    result = _check(RdfGraphSource(name="faulty", turtle=FAULTY))

    assert not {"<http://example.invalid/held>", "<http://example.invalid/versioned>"} & {
        finding.focus for finding in result.findings
    }


def test_rgs_seed_model_keeps_its_findings_and_gains_only_qp_13() -> None:
    # Spec: the orchestrator's decisions of 10 Dec (package ontology-imports): leaving imported
    # ontologies' headers to their owners changes nothing in RG's shipped model (only FCO is
    # imported there, and its header is complete), and QP-13 adds one warning per import RG does not
    # hold: OA and PROV for FCO, HiCO and PROV for FCX, PROV for RGO. Before: 37 warnings.
    # Package held-imports (decision 3(b) met in the check engine: a held module is reasoned
    # on, never checked) leaves these numbers as they are: RG holds no module, since FCO is
    # imported by FCX and RGO from the same repository and stays RG's own, and no module
    # imports its OWL-Time. FCO's and FCX's warnings stay theirs.
    modules = sorted(
        (SERVER / "seed" / "rg" / "rg-derived" / "items" / "ontology-modules").glob("*.ttl")
    )
    result = _check(*(RdfGraphSource(name=path.name, turtle=path.read_bytes()) for path in modules))

    assert result.status is CheckStatus.PASSED
    assert {finding.severity for finding in result.findings} == {FindingSeverity.WARNING}
    assert result.finding_count == 42
    assert sorted(
        (finding.focus, finding.message.split(" ")[6].rstrip(","))
        for finding in result.findings
        if _rule(finding.message) == "QP-13"
    ) == [
        ("<https://hisqu.de/fco>", "http://www.w3.org/ns/oa#"),
        ("<https://hisqu.de/fco>", "http://www.w3.org/ns/prov#"),
        ("<https://hisqu.de/fcx>", "http://purl.org/emmedi/hico"),
        ("<https://hisqu.de/fcx>", "http://www.w3.org/ns/prov#"),
        ("<https://hisqu.de/rgo>", "http://www.w3.org/ns/prov#"),
    ]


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


def test_the_shipped_terms_vocabulary_is_held_and_triggers_no_qp_13_on_an_ordinary_project() -> (
    None
):
    # Spec: DMW's injected terms vocabulary is reasoned on and never checked (held-imports):
    # an ordinary project gets no QP-13 warning on <https://w3id.org/hisqu/dmw/terms>.
    item_id = ItemId.parse("01a15806-d722-75c5-a78e-28ba8305c95a")
    module = CheckedItemFile(
        kind=ProjectItemKind.ONTOLOGY_MODULE,
        item_id=item_id,
        reference=f"{item_id}@{'1' * 40}",
        content=ORDINARY,
    )
    request = version_checks((module,)).model_request()

    assert DMW_TERMS_VOCABULARY_NAME in {source.name for source in request.held}
    assert DMW_TERMS_VOCABULARY_NAME not in {source.name for source in request.model}
    result = _run_quality(request)
    assert result.status is CheckStatus.PASSED
    assert result.findings == ()


def test_rgs_model_request_holds_the_shipped_terms_and_keeps_only_rgs_five_qp_13_warnings() -> None:
    # Spec: through VersionChecks.model_request (with DMW's injected terms vocabulary held),
    # RG keeps exactly its own five QP-13 warnings and gets none on DMW's terms vocabulary.
    library = version_checks(checked_items("library"))
    request = version_checks(checked_items("rg"), pinned_repositories("rg")).model_request(
        library_checks=library.graph_checks(CheckedGraph.MODEL)
    )

    result = _run_quality(request)
    assert result.status is CheckStatus.PASSED
    assert all(finding.focus != "<https://w3id.org/hisqu/dmw/terms>" for finding in result.findings)
    assert sorted(
        (finding.focus, finding.message.split(" ")[6].rstrip(","))
        for finding in result.findings
        if _rule(finding.message) == "QP-13"
    ) == [
        ("<https://hisqu.de/fco>", "http://www.w3.org/ns/oa#"),
        ("<https://hisqu.de/fco>", "http://www.w3.org/ns/prov#"),
        ("<https://hisqu.de/fcx>", "http://purl.org/emmedi/hico"),
        ("<https://hisqu.de/fcx>", "http://www.w3.org/ns/prov#"),
        ("<https://hisqu.de/rgo>", "http://www.w3.org/ns/prov#"),
    ]
