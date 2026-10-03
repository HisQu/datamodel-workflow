"""Decision previews preserve exact owned patches without scientific approval."""

from dataclasses import replace
import json

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDFS

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel.design.proposals import ModelProposal
from datamodel_workflow.datamodel.design.review import preview_model_merge
from tests.pipeline.fixtures import EX, model_response, ontology_context, rdf


def test_replacement_and_prior_removals_survive_authored_proposal():
    context = ontology_context()
    original = context.base.modules[0].content.decode()
    base = replace(
        context.base,
        modules=(
            rdf(
                "core.ttl",
                original + f'<{EX}Person> <{RDFS.label}> "Old" . '
                f'<{EX}name> <{RDFS.comment}> "Obsolete" .',
            ),
        ),
    )
    response = model_response()
    response["tbox"] += f'<{EX}Person> <{RDFS.label}> "New" .'
    response["tbox_removals_nt"] = f'<{EX}name> <{RDFS.comment}> "Obsolete" .'
    source = ModelProposal.model_validate_json(json.dumps(response))
    preview = preview_model_merge(
        source,
        (
            {
                "operation": "merge",
                "source_iri": EX + "Person",
                "target_iri": EX + "Person",
                "fields": {str(RDFS.label): "replace"},
            },
        ),
        base=base,
        edit=context.edit,
        shape_modules=context.shape_modules,
    )
    assert preview.proposal is not None and not preview.conflicts
    graph = Graph().parse(data=preview.proposal.tbox, format="turtle")
    removals = Graph().parse(data=preview.proposal.tbox_removals_nt, format="nt")
    old_label = (URIRef(EX + "Person"), RDFS.label, Literal("Old"))
    old_comment = (URIRef(EX + "name"), RDFS.comment, Literal("Obsolete"))
    assert (URIRef(EX + "Person"), RDFS.label, Literal("New")) in graph
    assert old_label not in graph and old_comment not in graph
    assert set(removals) == {old_label, old_comment}
    assert preview.patch["staged_removals_count"] == 2
    assert preview.proposal.evidence == source.evidence
    assert preview.proposal.queries == source.queries
    assert preview.proposal.shapes == source.shapes
    assert old_label in Graph().parse(data=base.modules[0].content, format="turtle")


@pytest.mark.parametrize(
    "decision,code",
    [
        (
            {"operation": "add", "target_document": "imported.ttl"},
            "result.model_merge_target",
        ),
        (
            {"operation": "merge", "target_iri": EX + "Imported"},
            "ontology.merge.target.unknown",
        ),
    ],
)
def test_imported_documents_and_entities_cannot_be_selected(decision, code):
    context = ontology_context()
    imported = rdf(
        "imported.ttl",
        f'<{EX}Imported> a <http://www.w3.org/2002/07/owl#Class> ; <{RDFS.label}> "Imported" .',
    )
    base = replace(context.base, modules=(*context.base.modules, imported))
    response = model_response()
    response["tbox"] += f'<{EX}Person> <{RDFS.label}> "Person" .'
    with pytest.raises(InvalidRequest) as failure:
        preview_model_merge(
            ModelProposal.model_validate_json(json.dumps(response)),
            ({**decision, "source_iri": EX + "Person"},),
            base=base,
            edit=context.edit,
            shape_modules=context.shape_modules,
        )
    assert failure.value.code == code


def test_rejection_transforms_abox_without_retaining_rejected_schema_changes():
    context = ontology_context()
    response = model_response()
    response["tbox"] += f'<{EX}Person> <{RDFS.label}> "Unwanted" .'
    source = ModelProposal.model_validate_json(json.dumps(response))
    preview = preview_model_merge(
        source,
        ({"operation": "reject", "source_iri": EX + "Person"},),
        base=context.base,
        edit=context.edit,
        shape_modules=context.shape_modules,
    )
    assert preview.proposal is not None
    assert not list(Graph().parse(data=preview.proposal.abox, format="turtle"))
    assert preview.abox_dropped_triples == 2
    assert preview.abox_dropped_subjects == (EX + "alice",)
    assert "Unwanted" not in preview.proposal.tbox
    assert preview.proposal.evidence == source.evidence


def test_blocking_package_conflict_returns_no_authored_proposal():
    context = ontology_context()
    response = model_response()
    response["tbox"] += (
        f'<{EX}New> a <http://www.w3.org/2002/07/owl#Class> ; <{RDFS.label}> "New" ; <{RDFS.subClassOf}> <{EX}Rejected> . '
        f'<{EX}Rejected> a <http://www.w3.org/2002/07/owl#Class> ; <{RDFS.label}> "Rejected" .'
    )
    preview = preview_model_merge(
        ModelProposal.model_validate_json(json.dumps(response)),
        (
            {
                "operation": "add",
                "source_iri": EX + "New",
                "target_document": "core.ttl",
            },
            {"operation": "reject", "source_iri": EX + "Rejected"},
        ),
        base=context.base,
        edit=context.edit,
        shape_modules=context.shape_modules,
    )
    assert preview.proposal is None
    assert any(conflict["blocking"] for conflict in preview.conflicts)
