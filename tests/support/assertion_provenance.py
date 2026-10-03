"""Test composition keeps validation separate from the pure assertion emitter."""

from rdflib import Graph
from datamodel_workflow.datamodel.design.proposals import (
    validate_assertion_evidence,
    EvidenceCheck,
)
from datamodel_workflow.provenance.assertion_evidence import (
    RecordedAssertionArtifact,
    emit_assertion_provenance,
)


def checked_assertion_provenance(
    graph: Graph, artifact: RecordedAssertionArtifact
) -> EvidenceCheck:
    check = validate_assertion_evidence(
        artifact.abox,
        artifact.evidence,
        tuple(
            source
            for source in artifact.sources
            if source.document.project_id == artifact.project_id
        ),
    )
    return emit_assertion_provenance(graph, artifact, check=check)
