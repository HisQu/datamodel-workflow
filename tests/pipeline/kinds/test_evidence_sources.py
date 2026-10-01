"""Target cardinality and authorized supporting evidence are distinct contracts."""

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.extraction.models import ExtractionProposal
from datamodel_workflow.extraction.precheck import precheck_proposal
from datamodel_workflow.generation.stages.modelling import AssertionEvidence
from datamodel_workflow.pipeline.kinds.common import evidence_sources, sources
from datamodel_workflow.pipeline.kinds.context import SourcesContext
from datamodel_workflow.pipeline.registry import StepFrame, StepServices
from datamodel_workflow.validation.models import RdfInput, RdfTerm


def source(name, text):
    reference = document_reference(
        project_id="test", corpus_id="test", document_id=name, revision="one", text=text
    )
    segment = segment_reference(
        document=reference, segment_id="header", text=text, start=0, end=len(text)
    )
    return SourceDocument(
        source_id=name, document=reference, text=text, segments=(segment,)
    )


def test_supporting_material_keeps_one_target_and_proves_exact_citation():
    target, material = source("target", "Petition"), source("material", "Alice")
    frozen = SourcesContext(documents=(target,), materials=(material,))
    frame = StepFrame(
        {},
        {"sources": frozen.model_dump(mode="json")},
        StepServices(lambda *args, **kwargs: None),
    )
    assert sources(frame).documents == (target,)
    assert evidence_sources(frame) == (target, material)
    ontology = "<https://test.example/Person> a <http://www.w3.org/2002/07/owl#Class> ."
    modules = (RdfInput("model.ttl", ontology.encode(), utf8_sha256(ontology)),)
    proposal = ExtractionProposal(
        summary="Person",
        abox="<https://test.example/alice> a <https://test.example/Person> .",
        evidence=(
            AssertionEvidence(
                subject_iri="https://test.example/alice",
                predicate_iri="http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
                object=RdfTerm("uri", "https://test.example/Person"),
                source_id="material",
                segment_id="header",
                start=0,
                end=5,
                quote="Alice",
                basis="explicit",
            ),
        ),
    )
    unauthorized = precheck_proposal(proposal, target, modules, 100)
    assert "unknown_source" in tuple(issue.code for issue in unauthorized)
    assert (
        precheck_proposal(
            proposal, target, modules, 100, additional_sources=(material,)
        )
        == ()
    )
    bad_quote = proposal.model_copy(
        update={
            "evidence": (proposal.evidence[0].model_copy(update={"quote": "Bobby"}),)
        }
    )
    rejected = precheck_proposal(
        bad_quote, target, modules, 100, additional_sources=(material,)
    )
    assert "invalid_source_span" in tuple(issue.code for issue in rejected)
