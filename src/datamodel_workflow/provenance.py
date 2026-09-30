"""One PROV-O mapping for verified recorded events, independent of persistence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal as EventLiteral

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from .content_hash import json_sha256
from .text_references import DocumentRef


PROVENANCE_NAMESPACE = "urn:dmw:provenance:"
RecordedEventKind = EventLiteral[
    "model_review", "cq_review", "artifact_review", "stage_review", "acceptance",
    "annotation_draft", "annotation_edit", "extraction_draft", "extraction_review",
    "cq_decision", "source_correction", "import_activation",
]

# Activities describe the actual recorded action, never approval inferred from
# generation, review, corpus activation or the identity of a record's owner.
EVENT_ROLES: dict[RecordedEventKind, str] = {
    "model_review": "review", "cq_review": "review", "artifact_review": "review",
    "stage_review": "review", "acceptance": "acceptance",
    "annotation_draft": "attempt", "annotation_edit": "annotation-edit",
    "extraction_draft": "attempt", "extraction_review": "review",
    "cq_decision": "cq-decision", "source_correction": "source-correction",
    "import_activation": "import-activation",
}


@dataclass(frozen=True, kw_only=True)
class RecordedEvent:
    """Facts supplied by an authorized loader after checking the stored identity."""

    kind: RecordedEventKind
    project_id: str
    identity: tuple[str | int, ...]
    output: URIRef
    inputs: tuple[URIRef, ...] = ()
    actor: URIRef | None = None
    created_at: datetime | None = None
    value: str | None = None


def identity_iri(project_id: str, role: str, identity: Any) -> URIRef:
    return URIRef(f"{PROVENANCE_NAMESPACE}{role}:{json_sha256((project_id, identity))}")


def entity(
    graph: Graph, project_id: str, role: str, identity: Any, label: str | None = None,
) -> URIRef:
    uri = identity_iri(project_id, f"entity:{role}", identity)
    graph.add((uri, RDF.type, PROV.Entity))
    if label is not None:
        graph.add((uri, DCTERMS.identifier, Literal(label)))
    return uri


def activity(graph: Graph, project_id: str, role: str, identity: Any) -> URIRef:
    uri = identity_iri(project_id, f"activity:{role}", identity)
    graph.add((uri, RDF.type, PROV.Activity))
    return uri


def person(graph: Graph, project_id: str, owner_id: str) -> URIRef:
    uri = identity_iri(project_id, "agent:person", owner_id)
    graph.add((uri, RDF.type, PROV.Person))
    return uri


def model_agent(graph: Graph, project_id: str, provider: str, model: str) -> URIRef:
    uri = identity_iri(project_id, "agent:software", (provider, model))
    graph.add((uri, RDF.type, PROV.SoftwareAgent))
    graph.add((uri, DCTERMS.identifier, Literal(f"{provider}/{model}")))
    return uri


def persisted_at(graph: Graph, output: URIRef, at: datetime | None) -> None:
    if at is not None:
        utc = at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)
        graph.add((output, PROV.generatedAtTime,
                   Literal(utc.isoformat().replace("+00:00", "Z"), datatype=XSD.dateTime)))


def document(graph: Graph, project_id: str, reference: DocumentRef) -> URIRef:
    return entity(graph, project_id, "document", reference.model_dump(mode="json"),
                  f"{reference.project_id}/{reference.corpus_id}/{reference.document_id}"
                  f"@{reference.revision}#{reference.text_sha256}")


def emit_recorded_event(graph: Graph, event: RecordedEvent) -> URIRef:
    action = activity(graph, event.project_id, EVENT_ROLES[event.kind], event.identity)
    graph.add((event.output, PROV.wasGeneratedBy, action))
    for reference in event.inputs:
        graph.add((action, PROV.used, reference))
    if event.actor is not None:
        graph.add((action, PROV.wasAssociatedWith, event.actor))
    persisted_at(graph, event.output, event.created_at)
    if event.value is not None:
        graph.add((event.output, PROV.value, Literal(event.value)))
    return action


def associate_plan(
    graph: Graph, project_id: str, action: URIRef, agent: URIRef, plan: URIRef,
) -> None:
    """Qualify an actual recorded execution association with its exact frozen plan."""
    graph.add((plan, RDF.type, PROV.Plan))
    association = identity_iri(project_id, "association", (str(action), str(agent), str(plan)))
    graph.add((association, RDF.type, PROV.Association))
    graph.add((action, PROV.wasAssociatedWith, agent))
    graph.add((action, PROV.qualifiedAssociation, association))
    graph.add((association, PROV.agent, agent))
    graph.add((association, PROV.hadPlan, plan))
