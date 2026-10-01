"""One PROV-O mapping for verified recorded events, independent of persistence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal as EventLiteral

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from datamodel_workflow.core.content_hash import canonical_json, json_sha256
from datamodel_workflow.core.text_references import DocumentRef

if TYPE_CHECKING:
    from .connections.receipts import SubmissionReceipt


PROVENANCE_NAMESPACE = "urn:dmw:provenance:"
PROVENANCE_SERIALIZER_VERSION = "dmw-symbolic-provenance-v2"
# The fixed serializer's emitted vocabulary, not a configurable ontology mapping.
PROVENANCE_TERM_ROLES = {
    **{
        f"prov:{name}": str(PROV[name])
        for name in (
            "Entity",
            "Activity",
            "Person",
            "SoftwareAgent",
            "Plan",
            "Association",
            "used",
            "wasGeneratedBy",
            "wasDerivedFrom",
            "wasAssociatedWith",
            "generatedAtTime",
            "value",
            "qualifiedAssociation",
            "agent",
            "hadPlan",
            "wasRevisionOf",
        )
    },
    **{
        f"rdf:{name}": str(RDF[name])
        for name in ("type", "Statement", "subject", "predicate", "object")
    },
    **{
        f"oa:{name}": str(Namespace("http://www.w3.org/ns/oa#")[name])
        for name in (
            "SpecificResource",
            "hasSource",
            "hasSelector",
            "TextPositionSelector",
            "start",
            "end",
            "Annotation",
            "hasBody",
            "hasTarget",
        )
    },
    **{
        f"dcterms:{name}": str(DCTERMS[name])
        for name in (
            "identifier",
            "type",
            "isPartOf",
            "description",
            "conformsTo",
            "subject",
        )
    },
    "xsd:dateTime": str(XSD.dateTime),
    "xsd:nonNegativeInteger": str(XSD.nonNegativeInteger),
}
PROVENANCE_SERIALIZER_SHA256 = json_sha256(
    {
        "version": PROVENANCE_SERIALIZER_VERSION,
        "namespace": PROVENANCE_NAMESPACE,
        "term_roles": PROVENANCE_TERM_ROLES,
    }
)
RecordedEventKind = EventLiteral[
    "model_review",
    "cq_review",
    "artifact_review",
    "stage_review",
    "acceptance",
    "annotation_draft",
    "annotation_edit",
    "extraction_draft",
    "extraction_review",
    "cq_decision",
    "source_correction",
    "import_activation",
]

# Activities describe the actual recorded action, never approval inferred from
# generation, review, corpus activation or the identity of a record's owner.
EVENT_ROLES: dict[RecordedEventKind, str] = {
    "model_review": "review",
    "cq_review": "review",
    "artifact_review": "review",
    "stage_review": "review",
    "acceptance": "acceptance",
    "annotation_draft": "attempt",
    "annotation_edit": "annotation-edit",
    "extraction_draft": "attempt",
    "extraction_review": "review",
    "cq_decision": "cq-decision",
    "source_correction": "source-correction",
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
    graph: Graph,
    project_id: str,
    role: str,
    identity: Any,
    label: str | None = None,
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


def requested_model(graph: Graph, project_id: str, provider: str, model: str) -> URIRef:
    """Configured request evidence, never a claim about the actual producer."""
    requested = entity(
        graph, project_id, "requested-model", (provider, model), f"{provider}/{model}"
    )
    graph.add((requested, DCTERMS.type, Literal("requested_model")))
    return requested


def emit_submission_receipts(
    graph: Graph,
    project_id: str,
    attempt: URIRef,
    receipts: tuple[SubmissionReceipt, ...],
) -> None:
    """Project immutable adapter facts without copying request/response bodies."""
    for receipt in receipts:
        action = activity(graph, project_id, "submission", receipt.receipt_id)
        graph.add((action, DCTERMS.isPartOf, attempt))
        if receipt.request_sha256 is not None:
            request = entity(
                graph,
                project_id,
                "request-hash",
                (receipt.receipt_id, receipt.request_sha256),
                receipt.request_sha256,
            )
            graph.add((action, PROV.used, request))
            persisted_at(graph, request, receipt.created_at)
        if receipt.requested_model is not None:
            graph.add(
                (
                    action,
                    PROV.used,
                    requested_model(
                        graph, project_id, receipt.provider, receipt.requested_model
                    ),
                )
            )
        facts = receipt.response_facts
        if facts is None:
            continue
        if facts.provider_model is not None:
            graph.add(
                (
                    action,
                    PROV.wasAssociatedWith,
                    model_agent(
                        graph, project_id, receipt.provider, facts.provider_model
                    ),
                )
            )
        if facts.request_id is not None:
            response = entity(
                graph,
                project_id,
                "provider-response",
                receipt.receipt_id,
                facts.request_id,
            )
            graph.add((response, PROV.wasGeneratedBy, action))
            persisted_at(graph, response, receipt.finished_at)
        if facts.runtime_facts is not None:
            reported = facts.runtime_facts.model_dump(mode="json")
            runtime = software_agent(
                graph, project_id, reported, facts.runtime_facts.adapter_id
            )
            graph.add((action, PROV.wasAssociatedWith, runtime))
            metadata = entity(
                graph, project_id, "reported-runtime", (receipt.receipt_id, reported)
            )
            graph.add((metadata, DCTERMS.type, Literal("reported_runtime_facts")))
            graph.add((metadata, PROV.value, Literal(canonical_json(reported))))
            graph.add((metadata, DCTERMS.subject, runtime))
            graph.add((metadata, PROV.wasGeneratedBy, action))


def person(graph: Graph, project_id: str, owner_id: str) -> URIRef:
    uri = identity_iri(project_id, "agent:person", owner_id)
    graph.add((uri, RDF.type, PROV.Person))
    return uri


def model_agent(graph: Graph, project_id: str, provider: str, model: str) -> URIRef:
    return software_agent(graph, project_id, (provider, model), f"{provider}/{model}")


def software_agent(graph: Graph, project_id: str, identity: Any, label: str) -> URIRef:
    """Record an actual software actor without inventing provider metadata."""
    uri = identity_iri(project_id, "agent:software", identity)
    graph.add((uri, RDF.type, PROV.SoftwareAgent))
    graph.add((uri, DCTERMS.identifier, Literal(label)))
    return uri


def persisted_at(graph: Graph, output: URIRef, at: datetime | None) -> None:
    if at is not None:
        utc = at.replace(tzinfo=UTC) if at.tzinfo is None else at.astimezone(UTC)
        graph.add(
            (
                output,
                PROV.generatedAtTime,
                Literal(utc.isoformat().replace("+00:00", "Z"), datatype=XSD.dateTime),
            )
        )


def document(graph: Graph, project_id: str, reference: DocumentRef) -> URIRef:
    return entity(
        graph,
        project_id,
        "document",
        reference.model_dump(mode="json"),
        f"{reference.project_id}/{reference.corpus_id}/{reference.document_id}"
        f"@{reference.revision}#{reference.text_sha256}",
    )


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
    graph: Graph,
    project_id: str,
    action: URIRef,
    agent: URIRef,
    plan: URIRef,
) -> None:
    """Qualify an actual recorded execution association with its exact frozen plan."""
    graph.add((plan, RDF.type, PROV.Plan))
    association = identity_iri(
        project_id, "association", (str(action), str(agent), str(plan))
    )
    graph.add((association, RDF.type, PROV.Association))
    graph.add((action, PROV.wasAssociatedWith, agent))
    graph.add((action, PROV.qualifiedAssociation, association))
    graph.add((association, PROV.agent, agent))
    graph.add((association, PROV.hadPlan, plan))
