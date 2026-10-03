"""Pure export projection of frozen accepted authority and checked query scope."""

from dataclasses import replace
from rdflib import Graph, URIRef

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    ResourceNotFound,
    stored_data_errors,
)
from ..extraction.release import AcceptedExtraction
from ..rdf.graphs import canonical_rdf_input, parse_rdf
from datamodel_workflow.datamodel.validation.graph_policy import named_subclass_links
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    applicable_cqs,
)
from .models import ExportPackage
from .serialization import export_package, immutable_graph


def accepted_export_package(
    accepted: AcceptedExtraction, subject_iri: str | None = None
) -> ExportPackage:
    """Project existing authority; do not run a second checker or provenance mapper."""
    release = accepted.release
    contract = accepted.validation_contract
    if subject_iri is not None:
        with stored_data_errors():
            data = parse_rdf(accepted.abox, contract.policy.max_triples)
        if not any(data.triples((URIRef(subject_iri), None, None))):
            raise ResourceNotFound("Entity is not a subject in this accepted export")
    release_identity: dict[str, object] = {
        "project_id": release.project_id,
        "branch": release.branch,
        "release_sha256": release.release_sha256,
    }
    identity: dict[str, object] = {
        **release_identity,
        "document": accepted.source.model_dump(mode="json"),
        "accepted_revision": accepted.accepted_revision,
        "acceptance_operation_id": accepted.operation_id,
    }
    dataset_identity: dict[str, object] = {
        **release_identity,
        "dataset_manifest_sha256": accepted.dataset_manifest_sha256,
        "dataset_check_sha256": accepted.dataset_check_sha256,
        "dataset_revision": accepted.dataset_revision,
    }
    graphs = [
        immutable_graph(
            role, source, identity=identity, max_triples=contract.policy.max_triples
        )
        for role, source in (
            ("data", accepted.abox),
            ("provenance", accepted.provenance),
        )
    ]
    release_artifacts = [
        ("datamodel:" + module.path, module) for module in contract.modules
    ]
    if contract.shapes is not None:
        release_artifacts.append(("shapes", contract.shapes))
    graphs.extend(
        immutable_graph(
            role,
            source,
            identity={
                **release_identity,
                "source_path": source.path,
                "source_sha256": source.sha256,
            },
            max_triples=contract.policy.max_triples,
        )
        for role, source in release_artifacts
    )
    schema = Graph()
    with stored_data_errors():
        for module in contract.modules:
            schema += parse_rdf(module, contract.policy.max_triples)
        # Query the frozen checked instance dataset and named class hierarchy.
        # Ontology individuals, shapes, provenance and historical releases are excluded.
        view = parse_rdf(
            contract.abox, contract.policy.max_triples
        ) + named_subclass_links(schema)
    graphs.append(
        immutable_graph(
            "cq-view",
            canonical_rdf_input("@export/cq-view.nt", view, format="nt"),
            identity=dataset_identity,
            max_triples=contract.policy.max_triples,
        )
    )
    cq_graph = next(
        g.descriptor.graph_iri for g in graphs if g.descriptor.role == "cq-view"
    )
    return export_package(
        graphs,
        facts={
            **identity,
            **dataset_identity,
            "accepted_at": accepted.accepted_at.isoformat(),
            "validation_scope": contract.policy.scope,
            "inference": contract.policy.inference,
            "cq_default_graph": cq_graph,
            "cq_policy_sha256": json_sha256(
                {
                    "scope": contract.policy.scope,
                    "inference": contract.policy.inference,
                    "version": contract.policy.version,
                }
            ),
        },
    )


def export_questions(accepted: AcceptedExtraction) -> tuple[CompetencyQuestion, ...]:
    contract = accepted.validation_contract
    questions = applicable_cqs(contract)
    if contract.current_sample_expectations is not None:
        questions = tuple(
            replace(cq, expected=contract.current_sample_expectations.get(cq.cq_id))
            for cq in questions
        )
    if any(
        not cq.query or cq.expected is None or not cq.expected.reviewed_revision
        for cq in questions
    ):
        raise IntegrityViolation(
            "accepted export lacks reviewed executable dataset questions"
        )
    return questions
