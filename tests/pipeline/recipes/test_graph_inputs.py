"""Recipe input nodes expose real declarations and preserve frozen identities."""

import json

import pytest
from pydantic import BaseModel

from datamodel_workflow.core.artifacts import ArtifactRef, SavedArtifactOrigin
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.knowledge.examples import (
    AcceptedExampleGroup,
    AcceptedResultRevision,
    Example,
    ExampleSlot,
)
from datamodel_workflow.knowledge.selection import (
    ResolvedOntologyPart,
)
from datamodel_workflow.datamodel.design.proposals import CQProposal, ProposedQuestion
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.recipe_graph import RecipeGraph, recipe_graph
from datamodel_workflow.pipeline.recipe_layout import RecipeLayout
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepFrame
from datamodel_workflow.steps.registry import ResultCodec, StepRegistry, StepSpec
from tests.pipeline.fixtures import SOURCE, ontology_context, prepared, source_document
from tests.support.knowledge import frozen_guidelines
from tests.support.recipe_graph import configured_recipe


def nodes(graph):
    return {node.id: node for node in graph.nodes}


def test_input_nodes_preserve_configuration_and_exact_binding_semantics():
    recipe = configured_recipe()
    graph = recipe_graph(recipe, REGISTRY)
    by_id = nodes(graph)
    assert by_id["context.sources"].config.applicability == recipe.applicability
    assert by_id["external.previous"].config.declared_type == "cqs"
    assert (
        by_id["material.comparison"].config.document == recipe.materials["comparison"]
    )
    assert (
        by_id["examples.questions.reviewed"].config.rule
        == recipe.steps[0].example_slots["reviewed"]
    )
    assert (
        by_id["ontology.questions.focus"].config.rule
        == recipe.steps[0].ontology_parts["focus"]
    )
    assert (
        by_id["examples.questions.reviewed"].recipe_path
        == "/steps/0/example_slots/reviewed"
    )
    assert by_id["material.comparison"].recipe_path == "/materials/comparison"
    assert by_id["context.instruction"].config.values == {}
    result_edges = [edge for edge in graph.edges if edge.edge_type == "result"]
    assert [
        (edge.producer, edge.consumer, edge.port, edge.result_type)
        for edge in result_edges
    ] == [
        ("external.previous", "questions", "cqs", "cqs"),
    ]
    selected = {
        (edge.producer, edge.port, edge.selection)
        for edge in graph.edges
        if edge.edge_type == "selection"
    }
    assert selected == {
        ("material.comparison", "sources", "comparison"),
        ("examples.questions.reviewed", "examples", "reviewed"),
        ("ontology.questions.focus", "ontology", "focus"),
    }
    assert all(
        edge.producer in graph.node_ids and edge.consumer in graph.node_ids
        for edge in graph.edges
    )
    restored = RecipeGraph.model_validate_json(graph.model_dump_json())
    encoded = json.dumps(restored.recipe.model_dump(mode="json", exclude={"source"}))
    assert recipe_graph(load_recipe(encoded, SOURCE), REGISTRY) == graph


def test_input_ids_do_not_depend_on_configuration_and_layout_is_not_semantic():
    recipe = configured_recipe()
    first = recipe_graph(recipe, REGISTRY)
    changed_step = recipe.steps[0].model_copy(
        update={
            "example_slots": {"reviewed": ExampleSlot(result_type="model", max_count=0)}
        }
    )
    changed = recipe.model_copy(update={"steps": (changed_step,)})
    second = recipe_graph(changed, REGISTRY)
    assert first.node_ids == second.node_ids
    assert first.semantic_sha256 != second.semantic_sha256
    layout = RecipeLayout.model_validate_json(
        json.dumps(
            {
                "positions": {
                    identity: {"x": index, "y": 0}
                    for index, identity in enumerate(first.node_ids)
                },
                "collapsed": [
                    "context.sources",
                    "material.comparison",
                    "external.previous",
                ],
            }
        )
    )
    before = first.model_dump_json()
    layout.require_graph(first, first.semantic_sha256)
    assert first.model_dump_json() == before
    with pytest.raises(InvalidRequest) as stale:
        layout.require_graph(second, first.semantic_sha256)
    assert stale.value.code == "recipe.layout_identity"
    bad = layout.model_copy(update={"collapsed": ("external.unbound",)})
    with pytest.raises(InvalidRequest) as unbound:
        bad.require_graph(first, first.semantic_sha256)
    assert unbound.value.code == "recipe.layout_node"


def test_graph_derives_custom_declared_context_without_inventing_unbound_ports():
    class Payload(BaseModel):
        text: str

    async def check(value: BaseModel, frame: StepFrame) -> StageReport:
        return StageReport(valid=True)

    spec = StepSpec(
        "custom",
        "computed",
        {},
        ("request_data",),
        ResultCodec("custom", Payload, "urn:test:Custom"),
        check,
    )
    graph = recipe_graph(
        Recipe(
            id="custom", source=SOURCE, steps=(RecipeStep(id="inspect", kind="custom"),)
        ),
        StepRegistry({"custom": spec}),
    )
    assert graph.node_ids == {"inspect", "context.request_data"}
    assert nodes(graph)["context.request_data"].config.context_name == "request_data"
    assert [(edge.producer, edge.consumer, edge.port) for edge in graph.edges] == [
        ("context.request_data", "inspect", "request_data")
    ]


@pytest.mark.asyncio
async def test_wildcard_binding_keeps_declared_port_and_actual_frozen_output_type():
    recipe = Recipe(
        id="reuse",
        source=SOURCE,
        external_inputs={"saved": "*"},
        steps=(
            RecipeStep(id="edit", kind="edit", inputs={"target": "external.saved"}),
        ),
    )
    prior = REGISTRY.codec("cqs").encode(
        "cq",
        CQProposal(
            questions=(
                ProposedQuestion(id="prior", question="Who?", rationale="Intent"),
            )
        ),
        StageReport(valid=True),
    )
    frozen = await prepared(
        REGISTRY, name="reuse", recipe=recipe, bound_inputs={"external.saved": prior}
    )
    graph = recipe_graph(recipe, REGISTRY, prepared=frozen)
    assert nodes(graph)["external.saved"].config.declared_type == "*"
    assert nodes(graph)["external.saved"].output == "cqs"
    assert nodes(graph)["edit"].inputs["target"].types == ("*",)
    assert nodes(graph)["edit"].output == "cqs"
    assert graph.edges[0].port == "target" and graph.edges[0].result_type == "cqs"


@pytest.mark.asyncio
async def test_verified_prepared_inputs_preserve_document_snapshot_example_and_result_refs():
    recipe = configured_recipe()
    context, guidelines = ontology_context(), frozen_guidelines()
    example_rule = recipe.steps[0].example_slots["reviewed"]
    example_document = source_document("accepted")
    accepted_ref = ArtifactRef(producer_id="model", kind="model", sha256="c" * 64)
    group = AcceptedExampleGroup(
        result_type="model",
        slot_id="reviewed",
        rule=example_rule,
        ontology_revision_sha256=context.base.closure_sha256,
        guideline_revision_sha256=guidelines.revision_sha256,
        examples=(
            Example(
                document=example_document.document,
                source_text=example_document.text,
                accepted_output={
                    "explanation": "Research",
                    "tbox": "Exact TBox",
                    "abox": "Exact ABox",
                },
                snapshot_sha256=context.base.closure_sha256,
                score=0.9,
                accepted=AcceptedResultRevision(
                    operation_id="accepted-1",
                    actor_id="owner",
                    run_id="previous",
                    reference=accepted_ref,
                    guideline_revision_sha256=guidelines.revision_sha256,
                ),
            ),
        ),
        requested_count=1,
        selection_reason="ranked_accepted_results",
    )
    module = context.base.modules[0]
    resolved = ResolvedOntologyPart(
        rule=recipe.steps[0].ontology_parts["focus"],
        closure_sha256=context.base.closure_sha256,
        content=module.content.decode(),
        sha256=utf8_sha256(module.content.decode()),
        source_hashes={module.path: module.sha256},
        total_triples=3,
    )
    context = context.model_copy(update={"parts": {"focus": resolved}})
    prior = REGISTRY.codec("cqs").encode(
        "cq",
        CQProposal(
            questions=(
                ProposedQuestion(id="prior", question="Who?", rationale="Intent"),
            )
        ),
        StageReport(valid=True),
    )
    origin = SavedArtifactOrigin(
        thread_id="thread",
        attempt_id="attempt",
        item_id="item",
        stage_id="cq",
        sha256=prior.reference.sha256,
    )
    prior = prior.model_copy(
        update={"reference": prior.reference.model_copy(update={"origin": origin})}
    )
    frozen = await prepared(
        REGISTRY,
        name="research",
        recipe=recipe,
        context=context,
        bound_inputs={"external.previous": prior},
        extra_context={
            "guidelines": guidelines,
            "examples": {"groups": [group.model_dump(mode="json")]},
        },
    )
    graph = recipe_graph(recipe, REGISTRY, prepared=frozen)
    by_id = nodes(graph)
    assert by_id["context.sources"].config.documents == tuple(
        document.document for document in frozen.documents
    )
    assert by_id["context.ontology"].config.snapshot == frozen.snapshot
    assert by_id["ontology.questions.focus"].config.resolved == resolved
    assert by_id["external.previous"].config.reference == prior.reference
    assert by_id["examples.questions.reviewed"].config.groups["questions"] == (group,)
    assert (
        by_id["examples.questions.reviewed"]
        .config.groups["questions"][0]
        .examples[0]
        .accepted.reference
        == accepted_ref
    )
    assert (
        by_id["context.instruction"].config.values["questions"].intent
        == "Record the exact name"
    )
    assert graph.node_ids == recipe_graph(recipe, REGISTRY).node_ids
    assert graph.semantic_sha256 == recipe_graph(recipe, REGISTRY).semantic_sha256
    with pytest.raises(InvalidRequest) as mismatched:
        recipe_graph(
            recipe.model_copy(update={"id": "other"}), REGISTRY, prepared=frozen
        )
    assert mismatched.value.code == "recipe.graph_prepared"
    altered = frozen.model_copy(
        update={
            "snapshot": frozen.snapshot.model_copy(update={"closure_sha256": "f" * 64})
        }
    )
    with pytest.raises(IntegrityViolation):
        recipe_graph(recipe, REGISTRY, prepared=altered)
