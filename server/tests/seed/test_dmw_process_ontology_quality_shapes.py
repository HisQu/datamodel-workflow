"""The quality shapes of the project "DMW process ontology" (VS-20 to VS-30, SH-8): the
audit's and the OOPS! pitfall checks as data, with VS-01 and VS-14 on the primary labels a
file writes, run by DMW's own checks on the graphs as written, with the vocabularies the
project holds. Today's drafts and few-shot examples break none, and each shape finds its
broken case and names the term at fault. Fictional terms
only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Final

import pytest

from dmw.data.module import build_check_engine
from dmw.kernel.checks import (
    CheckRequest,
    CheckResult,
    CheckStatus,
    FindingSeverity,
    InferenceMode,
    RdfGraphSource,
    ShapesCheck,
)
from dmw.kernel.config import load_settings
from dmw.kernel.released_ontologies import released_ontology

DEVELOPMENT_SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
QUALITY_SHAPES: Final = DEVELOPMENT_SEED / "items" / "shapes" / "ontology-quality-shapes.ttl"
HELD: Final = tuple(sorted((DEVELOPMENT_SEED / "items" / "ontology-modules").glob("*.ttl")))
"""PROV-O, P-Plan 1.3 and SKOS, which the project holds: its checks reason on them and read
their declarations, never checking them (package held-imports)."""

CLEAN: Final = """
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix dmwp: <https://w3id.org/hisqu/dmw/process#> .
@prefix obo: <http://purl.obolibrary.org/obo/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

obo:IAO_0000115 a owl:AnnotationProperty .
skos:scopeNote a owl:AnnotationProperty .
dmwp:Source a owl:Class ; rdfs:label "source"@en , "Quelle"@de ;
    obo:IAO_0000115 "A source named by its SHA-256 digest, dated in RFC-3339, in UTF-8."@en ,
        "Eine Quelle, datiert nach ISO-8601."@de ;
    skos:scopeNote "Paper or scan."@en , "Papier oder Scan."@de .
dmwp:Letter a owl:Class ; rdfs:subClassOf dmwp:Source ;
    rdfs:label "letter"@en , "Brief"@de ; skos:prefLabel "letter"@en , "Schreiben"@de ;
    rdfs:isDefinedBy <https://w3id.org/hisqu/dmw/process> ;
    obo:IAO_0000115 "A letter."@en , "Ein Brief."@de .
dmwp:Postcard a owl:Class ; rdfs:subClassOf dmwp:Source ;
    rdfs:label "postcard"@en , "Postkarte"@de ;
    rdfs:isDefinedBy <https://w3id.org/hisqu/dmw/process> .
dmwp:sentBy a owl:ObjectProperty ; rdfs:label "sent by"@en , "gesendet von"@de ;
    rdfs:domain dmwp:Letter ; rdfs:range dmwp:Source .
<https://w3id.org/hisqu/dmw/process/platform>
    dcterms:isPartOf <https://w3id.org/hisqu/dmw/process> .
dmwp:Inbox a owl:Class ; rdfs:subClassOf dmwp:Source ;
    rdfs:label "inbox"@en , "Posteingang"@de ;
    rdfs:isDefinedBy <https://w3id.org/hisqu/dmw/process/platform> .
"""
"""A fictional ontology no quality shape finds anything in: standard names such as
SHA-256 in a definition are no record codes, a module's term may name core terms, and a
display word (skos:prefLabel) may be a term's primary label too."""

BLOCKS: Final = FindingSeverity.VIOLATION
WARNS: Final = FindingSeverity.WARNING
BROKEN: Final = (
    # shape, what breaks it (added to CLEAN), the terms its findings name, their severity
    ("VS-20", 'dmwp:Letter obo:IAO_0000115 "A written letter."@en .', {"Letter"}, BLOCKS),
    ("VS-21", 'dmwp:Letter skos:scopeNote "Paper only."@en .', {"Letter"}, BLOCKS),
    ("VS-21", 'dmwp:Source skos:scopeNote "Papier."@fr .', {"Source"}, BLOCKS),
    (
        "VS-22",
        'dmwp:Postcard rdfs:comment "A postcard, as X-05 decided."@en .',
        {"Postcard"},
        BLOCKS,
    ),
    (
        "VS-22",
        'dmwp:Postcard skos:scopeNote "See F72."@en , "Siehe F72."@de .',
        {"Postcard"},
        BLOCKS,
    ),
    (
        "VS-22",
        'dmwp:Kinds a skos:ConceptScheme ; skos:scopeNote "V6 rules it."@en , "V6 regelt es."@de .',
        {"Kinds"},
        BLOCKS,
    ),
    (
        "VS-22",
        "dcterms:description a owl:AnnotationProperty . <https://w3id.org/hisqu/dmw/process>"
        ' a owl:Ontology ; dcterms:description "Built as ADR-0029 decided."@en .',
        {"<https://w3id.org/hisqu/dmw/process>"},
        BLOCKS,
    ),
    (
        "VS-20",
        'dmwp:Kind a skos:Concept ; obo:IAO_0000115 "One."@en , "A kind."@en .',
        {"Kind"},
        BLOCKS,
    ),
    ("VS-23", "dmwp:Postcard rdfs:subClassOf dmwp:Card .", {"Card"}, BLOCKS),
    (
        "VS-23",
        "dmwp:Postcard rdfs:subClassOf"
        " [ a owl:Restriction ; owl:onProperty dmwp:sentBy ; owl:someValuesFrom dmwp:Sender ] .",
        {"Sender"},
        BLOCKS,
    ),
    ("VS-24", 'dmwp:Letter dmwp:archiveNote "Box 3" .', {"Letter"}, BLOCKS),
    ("VS-25", "dmwp:Source rdfs:subClassOf dmwp:Letter .", {"Source", "Letter"}, BLOCKS),
    ("VS-26", "dmwp:sentBy rdfs:range dmwp:Postcard .", {"sentBy"}, BLOCKS),
    ("VS-30", "dmwp:Letter rdfs:subClassOf dmwp:Inbox .", {"Letter"}, BLOCKS),
    ("VS-30", "dmwp:Inbox owl:equivalentClass dmwp:Postcard .", {"Postcard"}, BLOCKS),
    ("VS-30", "dmwp:Inbox owl:disjointWith dmwp:Postcard .", {"Postcard"}, BLOCKS),
    ("VS-30", "dmwp:Inbox owl:sameAs dmwp:Postcard .", {"Postcard"}, BLOCKS),
    (
        "VS-30",
        "dmwp:sentBy rdfs:isDefinedBy <https://w3id.org/hisqu/dmw/process> ;"
        " owl:propertyChainAxiom ( dmwp:sentBy dmwp:filedIn ) ."
        " dmwp:filedIn a owl:ObjectProperty ; rdfs:label 'filed in'@en , 'abgelegt in'@de ;"
        " rdfs:isDefinedBy <https://w3id.org/hisqu/dmw/process/platform> .",
        {"sentBy"},
        BLOCKS,
    ),
    # A core class typed with a module's class: the core release would lose the type (B2).
    ("VS-30", "dmwp:Letter a dmwp:Inbox .", {"Letter"}, BLOCKS),
    (
        "VS-30",
        "dmwp:first_draft a owl:NamedIndividual , dmwp:Inbox ;"
        " rdfs:label 'first draft'@en , 'erster Entwurf'@de ;"
        " rdfs:isDefinedBy <https://w3id.org/hisqu/dmw/process> .",
        {"first_draft"},
        BLOCKS,
    ),
    (
        "VS-27",
        "dmwp:old_letter a owl:Class ; rdfs:subClassOf dmwp:Letter ;"
        " rdfs:label 'old letter'@en , 'alter Brief'@de .",
        {"old_letter"},
        BLOCKS,
    ),
    (
        "VS-27",
        "dmwp:SentBy a owl:ObjectProperty ; rdfs:label 'Sent by'@en , 'Gesendet von'@de .",
        {"SentBy"},
        BLOCKS,
    ),
    (
        "VS-28",
        "dmwp:Envelope a owl:Class ; rdfs:label 'envelope'@en , 'Umschlag'@de .",
        {"Envelope"},
        WARNS,
    ),
    (
        "VS-29",
        "dmwp:LoveLetter a owl:Class ; rdfs:subClassOf dmwp:Letter ;"
        " rdfs:label 'love letter'@en , 'Liebesbrief'@de .",
        {"Letter"},
        WARNS,
    ),
    # VS-01 and VS-14 judge written rdfs:label values; a SKOS display word is none, also
    # when the same words are a written label too (review R3-4).
    ("VS-01", 'dmwp:Letter rdfs:label "missive"@en .', {"Letter"}, BLOCKS),
    ("VS-01", 'dmwp:Letter rdfs:label "Schreiben"@de .', {"Letter"}, BLOCKS),
    (
        "VS-01",
        "dmwp:Notecard a owl:Class ; rdfs:subClassOf dmwp:Source ;"
        " skos:prefLabel 'note card'@en , 'Notizkarte'@de .",
        {"Notecard"},
        BLOCKS,
    ),
    (
        "VS-14",
        "dmwp:Notecard a owl:Class ; rdfs:subClassOf dmwp:Source ;"
        " rdfs:label 'letter'@en , 'Notizkarte'@de ; skos:prefLabel 'letter'@en .",
        {"Notecard", "Letter"},
        BLOCKS,
    ),
)


async def _quality_result(*turtles: bytes) -> CheckResult:
    engine = build_check_engine(load_settings(local_configuration_file=None).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=tuple(
                    RdfGraphSource(name=f"graph {index}", turtle=turtle)
                    for index, turtle in enumerate(turtles)
                ),
                data=(),
                held=tuple(
                    RdfGraphSource(name=path.stem, turtle=path.read_bytes()) for path in HELD
                ),
                shapes_checks=(
                    ShapesCheck(
                        check_id="quality",
                        shapes=RdfGraphSource(name="quality", turtle=QUALITY_SHAPES.read_bytes()),
                        inference=InferenceMode.NONE,
                    ),
                ),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()
    (result,) = report.results
    return result


def _shape(message: str) -> str:
    return message.split(" ", 1)[0].rstrip(":")


@pytest.mark.asyncio
async def test_todays_drafts_and_examples_break_no_quality_shape() -> None:
    examples = sorted((DEVELOPMENT_SEED / "items" / "few-shot-examples").glob("*.json"))
    result = await _quality_result(
        released_ontology("dmw-process").turtle,
        released_ontology("dmw-terms").turtle,
        *(str(json.loads(path.read_bytes())["output_turtle"]).encode() for path in examples),
    )

    assert result.status is CheckStatus.PASSED, result.summary
    # Today's warnings, each kept on purpose; a new one shows here (the ratchet's baseline).
    assert {(_shape(f.message), f.focus) for f in result.findings} == {
        # Typed only in the context graphs of a term alignment check (context_graphs.py).
        ("VS-28", "<https://w3id.org/hisqu/dmw/terms#NewTerm>"),
        ("VS-28", "<https://w3id.org/hisqu/dmw/terms#TriggerProperty>"),
        # Kind hierarchies whose second kind has not come yet.
        ("VS-29", "<https://w3id.org/hisqu/dmw/process#WorkflowStep>"),
        ("VS-29", "<https://w3id.org/hisqu/dmw/process#ResponseKind>"),
        # A released document or segment version is one (audit Q05, dmw-terms); a corpus
        # entry a step takes has no class of its own beside it.
        ("VS-29", "<https://w3id.org/hisqu/dmw/process#Document>"),
        ("VS-29", "<https://w3id.org/hisqu/dmw/process#Segment>"),
    }


@pytest.mark.asyncio
async def test_the_clean_fixture_has_no_finding() -> None:
    result = await _quality_result(CLEAN.encode())

    assert (result.status, result.findings) == (CheckStatus.PASSED, ())


@pytest.mark.asyncio
@pytest.mark.parametrize(("shape", "breaking", "terms", "severity"), BROKEN)
async def test_each_quality_shape_finds_its_broken_case(
    shape: str, breaking: str, terms: set[str], severity: FindingSeverity
) -> None:
    result = await _quality_result(f"{CLEAN}\n{breaking}\n".encode())

    found = [finding for finding in result.findings if _shape(finding.message) == shape]
    assert {finding.focus for finding in found} == {
        term if term.startswith("<") else f"<https://w3id.org/hisqu/dmw/process#{term}>"
        for term in terms
    }
    assert {finding.severity for finding in found} == {severity}
    # Only a violation fails the check, and each broken case breaks only its own shape.
    violations = {_shape(f.message) for f in result.findings if f.severity is BLOCKS}
    if severity is BLOCKS:
        assert (result.status, violations) == (CheckStatus.FAILED, {shape})
    else:
        assert (result.status, violations) == (CheckStatus.PASSED, set())
