"""Replacement records name prior acceptance authority without rewriting history."""

import json

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV

from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.provenance.recorded_events import activity, entity
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.steps.kinds.human import AcceptedRecord, SupersededAcceptance
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from tests.pipeline.fixtures import SOURCE, prepared, scripted_service


async def reviewed_acceptance(target, operation_id, supersedes=None):
    recipe = Recipe(
        id="review-recorded-annotations",
        source=SOURCE,
        external_inputs={"prior": "annotations"},
        steps=(
            RecipeStep(id="review", kind="review", inputs={"target": "external.prior"}),
            RecipeStep(
                id="accept",
                kind="accept",
                inputs={"target": "external.prior", "review": "review"},
            ),
        ),
    )
    frozen = await prepared(
        REGISTRY,
        name="annotation",
        recipe=recipe,
        bound_inputs={"external.prior": target},
    )

    async def accept(result, actor, operation):
        return AcceptedRecord(
            target=result.reference,
            actor_id=actor,
            operation_id=operation,
            supersedes=supersedes,
        )

    async def save(checkpoint):
        return None

    inputs = {
        "review": HumanInput(
            step_id="review",
            actor_id="owner",
            reason="Reviewed the recorded source",
            payload={"decision": "accept"},
        ),
        "accept": HumanInput(
            step_id="accept",
            actor_id="owner",
            reason="Replace the current accepted annotation",
            payload={"operation_id": operation_id},
        ),
    }
    async with scripted_service([]) as service:
        result = await run(
            frozen,
            RunPorts(
                REGISTRY,
                build_provider_execution(service),
                StepServices(run_bounded, accept=accept),
                save,
            ),
            human_inputs=inputs,
        )
    assert result.status == "complete"
    assert result.checkpoints[-1].calls_used == 0
    return frozen, result.checkpoints


@pytest.mark.asyncio
@pytest.mark.parametrize("saved_origin", [False, True])
async def test_reacceptance_records_exact_prior_operation_and_target(saved_origin):
    target = REGISTRY.codec("annotations").encode(
        "annotate",
        AnnotationDraft(header=({"type": "Person", "value": "Alice"},), subentries=()),
        StageReport(valid=True),
    )
    if saved_origin:
        reference = target.reference
        target = target.model_copy(
            update={
                "reference": reference.model_copy(
                    update={
                        "origin": SavedArtifactOrigin(
                            thread_id="original-thread",
                            attempt_id="original-run",
                            item_id="original-item",
                            stage_id=reference.producer_id,
                            sha256=reference.sha256,
                        )
                    }
                )
            }
        )
    first, prior_checkpoints = await reviewed_acceptance(target, "first-acceptance")
    before = build_provenance(
        first, prior_checkpoints, REGISTRY, bounded_executor=run_bounded
    )
    frozen_history = set(before)
    replacement = SupersededAcceptance(
        target=target.reference,
        run_id=first.run_id,
        operation_id="first-acceptance",
    )
    second, checkpoints = await reviewed_acceptance(
        target, "second-acceptance", replacement
    )
    graph = build_provenance(
        second, checkpoints, REGISTRY, bounded_executor=run_bounded
    )
    statuses = {
        node: json.loads(str(graph.value(node, PROV.value)))
        for node in graph.subjects(DCTERMS.type, Literal("assertion-status"))
    }
    (superseded,) = (
        node for node, value in statuses.items() if value["status"] == "superseded"
    )
    assert statuses[superseded] == {
        "status": "superseded",
        "target_sha256": target.reference.sha256,
        "operation_id": "first-acceptance",
        "replaced_by_operation_id": "second-acceptance",
    }
    identity = target.reference.model_dump(mode="json")
    prior_target = entity(
        Graph(),
        "project",
        "result",
        identity if saved_origin else (first.run_id, identity),
    )
    assert graph.value(superseded, PROV.wasDerivedFrom) == prior_target
    assert graph.value(superseded, PROV.wasGeneratedBy) == activity(
        Graph(), "project", "accept", (second.run_id, 1, "accept")
    )
    assert sum(value["status"] == "accepted" for value in statuses.values()) == 2
    assert not list(graph.triples((None, PROV.wasRevisionOf, None)))
    assert frozen_history == set(
        build_provenance(
            first, prior_checkpoints, REGISTRY, bounded_executor=run_bounded
        )
    )
    assert all(
        json.loads(str(before.value(node, PROV.value)))["status"] == "accepted"
        for node in before.subjects(DCTERMS.type, Literal("assertion-status"))
    )
