"""Symbolic PROV-O and Web Annotation for recorded, exactly sourced assertions.

Domain vocabulary comes from the recorded assertion, never an RG namespace.
Reification records a claim without asserting it as historical truth. Exact RDF
term values are included; additional quoted passages and private rationales are
not copied from the protected history into this projection.
"""

from __future__ import annotations

from dataclasses import dataclass

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from datamodel_workflow.ontology_design.proposals import (
    AssertionEvidence,
    EvidenceCheck,
    validate_assertion_evidence,
)
from datamodel_workflow.core.source import SourceDocument
from .recorded_events import document, entity, identity_iri

OA = Namespace("http://www.w3.org/ns/oa#")


@dataclass(frozen=True, kw_only=True)
class RecordedAssertionArtifact:
    """An authorized adapter supplies the actual output, event and frozen sources."""

    project_id: str
    output: URIRef
    action: URIRef
    abox: str
    evidence: tuple[AssertionEvidence, ...]
    sources: tuple[SourceDocument, ...]


def _verified_claim(
    graph: Graph,
    artifact: RecordedAssertionArtifact,
    claim: AssertionEvidence,
    assertion: URIRef,
    source: SourceDocument,
) -> None:
    reference = document(graph, artifact.project_id, source.document)
    graph.add((assertion, RDF.type, RDF.Statement))
    graph.add((assertion, RDF.subject, URIRef(claim.subject_iri)))
    graph.add((assertion, RDF.predicate, URIRef(claim.predicate_iri)))
    term = claim.object
    obj = (
        URIRef(term.value)
        if term.kind == "uri"
        else Literal(
            term.value,
            lang=term.language,
            datatype=URIRef(term.datatype) if term.datatype else None,
        )
    )
    graph.add((assertion, RDF.object, obj))
    graph.add((assertion, PROV.wasDerivedFrom, reference))
    graph.add((artifact.action, PROV.used, reference))

    identity = (
        str(assertion),
        source.document.model_dump(mode="json"),
        claim.segment_id,
        claim.start,
        claim.end,
    )
    target = identity_iri(artifact.project_id, "source-passage", identity)
    selector = identity_iri(artifact.project_id, "text-position", identity)
    graph.add((target, RDF.type, OA.SpecificResource))
    graph.add((target, OA.hasSource, reference))
    graph.add((target, OA.hasSelector, selector))
    graph.add((selector, RDF.type, OA.TextPositionSelector))
    graph.add(
        (selector, OA.start, Literal(claim.start, datatype=XSD.nonNegativeInteger))
    )
    graph.add((selector, OA.end, Literal(claim.end, datatype=XSD.nonNegativeInteger)))

    annotation = identity_iri(artifact.project_id, "assertion-annotation", identity)
    graph.add((annotation, RDF.type, OA.Annotation))
    graph.add((annotation, OA.hasBody, assertion))
    graph.add((annotation, OA.hasTarget, target))
    graph.add((annotation, PROV.wasGeneratedBy, artifact.action))


def emit_assertion_provenance(
    graph: Graph,
    artifact: RecordedAssertionArtifact,
) -> EvidenceCheck:
    """Project each recorded claim; only validated support gets source selectors.

    One shared check parses the ABox once and checks all exact spans/triples.
    Failed or incomplete outputs retain their event and unverified claim entities.
    Position selectors use the source contract's half-open Unicode code points.
    No additional quote, rationale, guessed passage or language tag is fabricated.
    """
    sources = tuple(
        source
        for source in artifact.sources
        if source.document.project_id == artifact.project_id
    )
    check = validate_assertion_evidence(artifact.abox, artifact.evidence, sources)
    invalid = {issue.location for issue in check.issues}
    global_failure = bool(
        invalid - {f"evidence.{index}" for index in range(len(artifact.evidence))}
    )
    by_id = {source.source_id: source for source in sources}
    for index, claim in enumerate(artifact.evidence):
        verified = (
            not global_failure
            and f"evidence.{index}" not in invalid
            and claim.basis != "unresolved"
        )
        assertion = entity(
            graph,
            artifact.project_id,
            "assertion-evidence",
            (
                str(artifact.output),
                claim.model_dump(mode="json"),
                by_id[claim.source_id].document.model_dump(mode="json")
                if verified
                else None,
            ),
        )
        graph.add((assertion, PROV.wasGeneratedBy, artifact.action))
        graph.add((assertion, PROV.wasDerivedFrom, artifact.output))
        graph.add((assertion, DCTERMS.type, Literal(claim.basis)))
        graph.add(
            (
                assertion,
                DCTERMS.type,
                Literal(
                    "verified-source-evidence"
                    if verified
                    else "unverified-source-evidence",
                ),
            )
        )
        if verified:
            _verified_claim(graph, artifact, claim, assertion, by_id[claim.source_id])
    return check
