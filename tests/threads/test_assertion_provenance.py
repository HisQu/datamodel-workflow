"""Exact RDF assertion provenance without guessed passages or execution authority."""

from tests.support.assertion_provenance import checked_assertion_provenance

from dataclasses import replace

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from datamodel_workflow.provenance.assertion_evidence import (
    OA,
    RecordedAssertionArtifact,
)
from datamodel_workflow.datamodel.design.proposals import AssertionEvidence
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.provenance.recorded_events import document, identity_iri
from datamodel_workflow.rdf.graphs import canonical_rdf_input
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.datamodel.validation.models import RdfTerm


TEXT = "😀Meten. dioc. Meten. dioc.\r\ne\u0301 rem."
ABOX = "<urn:factoid:1> <urn:asserts:state> <urn:state:1> ."


def _source(*, corpus: str = "archive", revision: str = "1") -> SourceDocument:
    reference = document_reference(
        project_id="research",
        corpus_id=corpus,
        document_id="same-local-id",
        revision=revision,
        text=TEXT,
    )
    return SourceDocument(
        source_id="selected",
        document=reference,
        text=TEXT,
        segments=(
            segment_reference(
                document=reference, segment_id="body", text=TEXT, start=0, end=len(TEXT)
            ),
        ),
    )


def _claim(**changes) -> AssertionEvidence:
    return AssertionEvidence.model_validate(
        {
            "subject_iri": "urn:factoid:1",
            "predicate_iri": "urn:asserts:state",
            "object": RdfTerm("uri", "urn:state:1"),
            "source_id": "selected",
            "segment_id": "body",
            "start": 14,
            "end": 26,
            "quote": "Meten. dioc.",
            "basis": "explicit",
            **changes,
        }
    )


def _artifact(**changes) -> RecordedAssertionArtifact:
    return RecordedAssertionArtifact(
        **{
            "project_id": "research",
            "output": identity_iri("research", "output", "stage-1"),
            "action": identity_iri("research", "activity", "attempt-1"),
            "abox": ABOX,
            "evidence": (_claim(),),
            "sources": (_source(),),
            **changes,
        }
    )


def test_selector_binds_recorded_second_mention_to_exact_revision_and_actual_producer():
    graph = Graph()
    artifact = _artifact()
    check = checked_assertion_provenance(graph, artifact)
    assert check.issues == ()
    statement = next(graph.subjects(RDF.type, RDF.Statement))
    assert (statement, RDF.subject, URIRef("urn:factoid:1")) in graph
    assert (statement, RDF.predicate, URIRef("urn:asserts:state")) in graph
    assert (statement, RDF.object, URIRef("urn:state:1")) in graph
    assert (statement, PROV.wasGeneratedBy, artifact.action) in graph
    assert (statement, PROV.wasDerivedFrom, artifact.output) in graph
    source = document(Graph(), "research", artifact.sources[0].document)
    assert (statement, PROV.wasDerivedFrom, source) in graph
    assert (artifact.action, PROV.used, source) in graph
    annotation = next(graph.subjects(OA.hasBody, statement))
    target = graph.value(annotation, OA.hasTarget)
    assert (target, RDF.type, OA.SpecificResource) in graph
    assert (target, OA.hasSource, source) in graph
    selector = graph.value(target, OA.hasSelector)
    assert (selector, RDF.type, OA.TextPositionSelector) in graph
    assert graph.value(selector, OA.start) == Literal(
        14, datatype=XSD.nonNegativeInteger
    )
    assert graph.value(selector, OA.end) == Literal(26, datatype=XSD.nonNegativeInteger)
    assert artifact.sources[0].text[14:26] == artifact.evidence[0].quote
    assert not list(graph.triples((URIRef("urn:factoid:1"), None, None)))
    serialized = canonical_rdf_input("provenance.nt", graph, format="nt").content
    assert b"Meten." not in serialized and "😀".encode() not in serialized
    assert not list(graph.triples((None, OA.exact, None)))


def test_interpretation_remains_distinct_and_literal_metadata_is_preserved():
    claim = _claim(
        object=RdfTerm("literal", "Metensis", language="la"),
        basis="interpretation",
        rationale="private interpretation rationale",
    )
    graph = Graph()
    checked_assertion_provenance(
        graph,
        _artifact(
            abox='<urn:factoid:1> <urn:asserts:state> "Metensis"@la .',
            evidence=(claim,),
        ),
    )
    statement = next(graph.subjects(RDF.type, RDF.Statement))
    assert (statement, RDF.object, Literal("Metensis", lang="la")) in graph
    assert (statement, DCTERMS.type, Literal("interpretation")) in graph
    assert (
        b"private interpretation rationale"
        not in canonical_rdf_input("p.nt", graph, format="nt").content
    )


def test_typed_literal_reification_matches_the_parsed_abox_value():
    abox = '<urn:factoid:1> <urn:asserts:state> "01"^^<http://www.w3.org/2001/XMLSchema#integer> .'
    claim = _claim(object=RdfTerm("literal", "1", datatype=str(XSD.integer)))
    graph = Graph()
    assert (
        checked_assertion_provenance(
            graph, _artifact(abox=abox, evidence=(claim,))
        ).issues
        == ()
    )
    statement = next(graph.subjects(RDF.type, RDF.Statement))
    expected = (
        Graph()
        .parse(data=abox, format="turtle")
        .value(
            URIRef(claim.subject_iri),
            URIRef(claim.predicate_iri),
        )
    )
    assert graph.value(statement, RDF.object) == expected
    assert graph.value(statement, RDF.object).datatype == XSD.integer


def test_combining_marks_and_crlf_offsets_use_unchanged_document_codepoints():
    quote = "e\u0301 rem."
    start = TEXT.index(quote)
    artifact = _artifact(evidence=(_claim(start=start, end=len(TEXT), quote=quote),))
    graph = Graph()
    assert checked_assertion_provenance(graph, artifact).issues == ()
    selector = next(graph.subjects(RDF.type, OA.TextPositionSelector))
    assert int(graph.value(selector, OA.start)) == start
    assert int(graph.value(selector, OA.end)) == len(TEXT)
    assert TEXT[start:] == quote


def test_shared_evidence_check_parses_the_abox_once_for_all_claims(monkeypatch):
    from datamodel_workflow.datamodel.design import proposals as modelling

    calls = []
    parse = modelling._abox_graph

    def counted(abox, max_triples):
        calls.append(abox)
        return parse(abox, max_triples)

    monkeypatch.setattr(modelling, "_abox_graph", counted)
    checked_assertion_provenance(
        Graph(), _artifact(evidence=(_claim(), _claim(quote="wrong")))
    )
    assert calls == [ABOX]


@pytest.mark.parametrize(
    "changes",
    [
        {"quote": "invented source quote"},
        {"source_id": "not-selected"},
        {"segment_id": "not-selected"},
        {"start": 15, "end": 27},
        {"predicate_iri": "urn:unasserted"},
        {"basis": "unresolved", "rationale": "private uncertainty"},
    ],
)
def test_unsupported_claim_retains_event_origin_without_selector_or_source_derivation(
    changes,
):
    graph = Graph()
    artifact = _artifact(evidence=(_claim(**changes),))
    checked_assertion_provenance(graph, artifact)
    assertion = next(graph.subjects(RDF.type, PROV.Entity))
    assert (assertion, PROV.wasGeneratedBy, artifact.action) in graph
    assert (assertion, PROV.wasDerivedFrom, artifact.output) in graph
    assert (assertion, DCTERMS.type, Literal("unverified-source-evidence")) in graph
    assert not list(graph.subjects(RDF.type, OA.TextPositionSelector))
    assert not list(graph.subjects(RDF.type, RDF.Statement))
    assert not list(graph.triples((artifact.action, PROV.used, None)))


def test_invalid_claim_does_not_suppress_independently_valid_claim():
    graph = Graph()
    checked_assertion_provenance(
        graph, _artifact(evidence=(_claim(quote="wrong"), _claim()))
    )
    assert len(list(graph.subjects(RDF.type, OA.TextPositionSelector))) == 1
    assert (
        len(list(graph.subjects(DCTERMS.type, Literal("unverified-source-evidence"))))
        == 1
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"abox": "not valid Turtle"},
        {"sources": ()},
        {"sources": (_source(), _source(corpus="other"))},
    ],
)
def test_incomplete_historical_inputs_remain_auditable_without_grounding(changes):
    graph = Graph()
    artifact = _artifact(**changes)
    check = checked_assertion_provenance(graph, artifact)
    assert check.issues
    assert list(graph.triples((None, PROV.wasGeneratedBy, artifact.action)))
    assert not list(graph.subjects(RDF.type, OA.TextPositionSelector))


def test_sources_and_repeated_attempts_do_not_share_claim_or_selector_identity():
    original = _artifact()
    outputs = []
    for artifact in (
        original,
        replace(original, sources=(_source(corpus="other"),)),
        replace(original, sources=(_source(revision="2"),)),
        replace(
            original,
            output=identity_iri("research", "output", "stage-2"),
            action=identity_iri("research", "activity", "attempt-2"),
        ),
    ):
        graph = Graph()
        checked_assertion_provenance(graph, artifact)
        outputs.append(
            (
                set(graph.subjects(RDF.type, RDF.Statement)),
                set(graph.subjects(RDF.type, OA.TextPositionSelector)),
            )
        )
    assert len({next(iter(selectors)) for _, selectors in outputs}) == 4
    # Different revision/corpus bindings must participate in assertion identity too.
    assert len({next(iter(statements)) for statements, _ in outputs}) == 4
    graph = Graph()
    checked_assertion_provenance(graph, original)
    first = canonical_rdf_input("p.nt", graph, format="nt")
    checked_assertion_provenance(graph, original)
    assert canonical_rdf_input("p.nt", graph, format="nt").content == first.content
