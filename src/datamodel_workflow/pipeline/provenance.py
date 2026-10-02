"""Project frozen pipeline inputs and recorded checkpoints through PROV-O."""

from datetime import datetime

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.core.content_hash import canonical_json
from datamodel_workflow.provenance.recorded_events import (
    RecordedEvent,
    associate_plan,
    document,
    emit_recorded_event,
    entity,
    person,
    software_agent,
)

from .models import Checkpoint, PreparedRun
from .recording import portable_checkpoint
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.steps.registry import StepRegistry


def _result(
    graph: Graph, project: str, result: StepResult, registry: StepRegistry, run_id: str
) -> URIRef:
    reference = result.reference
    identity = reference.model_dump(mode="json")
    output = entity(
        graph,
        project,
        "result",
        identity if reference.origin is not None else (run_id, identity),
        reference.sha256,
    )
    graph.add((output, DCTERMS.description, Literal(canonical_json(identity))))
    graph.add(
        (output, DCTERMS.type, Literal(registry.codec(reference.kind).provenance_type))
    )
    graph.add(
        (output, RDF.type, URIRef(registry.codec(reference.kind).provenance_type))
    )
    graph.add((output, PROV.value, Literal(canonical_json(result.payload))))
    return output


def _exchanges(
    graph: Graph,
    project: str,
    run_id: str,
    checkpoint: Checkpoint,
    facts: URIRef,
    action: URIRef,
) -> None:
    responses = tuple(
        message for message in checkpoint.transcript if message.role == "assistant"
    )
    responses = (
        responses[-len(checkpoint.usage_by_call) :] if checkpoint.usage_by_call else ()
    )
    for index, response in enumerate(responses):
        usage = (
            checkpoint.usage_by_call[index]
            if index < len(checkpoint.usage_by_call)
            else None
        )
        exchange = entity(
            graph, project, "model-exchange", (run_id, checkpoint.step_id, index)
        )
        recorded = {
            "response": response.model_dump(mode="json"),
            "usage": usage.model_dump(mode="json") if usage is not None else None,
        }
        graph.add((exchange, DCTERMS.type, Literal("model-exchange")))
        graph.add((exchange, PROV.value, Literal(canonical_json(recorded))))
        graph.add((exchange, PROV.wasGeneratedBy, action))
        graph.add((exchange, PROV.wasDerivedFrom, facts))


def build_provenance(
    prepared: PreparedRun,
    checkpoints: tuple[Checkpoint, ...],
    registry: StepRegistry,
) -> Graph:
    """Unknown provider identities remain unknown; reuse records no approval."""
    graph = Graph()
    project = prepared.scope.project_id
    plan = entity(graph, project, "recipe", prepared.recipe_sha256)
    graph.add((plan, RDF.type, PROV.Plan))
    graph.add(
        (
            plan,
            PROV.value,
            Literal(canonical_json(prepared.recipe.model_dump(mode="json"))),
        )
    )
    frozen = entity(
        graph, project, "prepared-run", (prepared.run_id, prepared.input_sha256)
    )
    graph.add((frozen, PROV.value, Literal(prepared.model_dump_json())))
    snapshot = entity(
        graph, project, "snapshot", prepared.snapshot.model_dump(mode="json")
    )
    sources = tuple(
        document(graph, project, source.document) for source in prepared.documents
    )
    results = {
        alias: _result(graph, project, result, registry, prepared.run_id)
        for alias, result in prepared.bound_inputs.items()
    }
    for checkpoint in checkpoints:
        checkpoint = portable_checkpoint(checkpoint)
        step = prepared.steps[checkpoint.ordinal]
        spec = registry.get(step.kind)
        inputs = (
            plan,
            frozen,
            snapshot,
            *sources,
            *(results[producer] for producer in step.inputs.values()),
        )
        output = (
            _result(graph, project, checkpoint.result, registry, prepared.run_id)
            if checkpoint.result is not None
            else entity(graph, project, "step-failure", (prepared.run_id, step.id))
        )
        actor = (
            person(graph, project, checkpoint.actor_id)
            if checkpoint.actor_mode == "person"
            else software_agent(
                graph, project, checkpoint.actor_id, checkpoint.actor_id
            )
        )
        action = emit_recorded_event(
            graph,
            RecordedEvent(
                kind="pipeline_step",
                project_id=project,
                identity=(prepared.run_id, checkpoint.ordinal, step.id),
                output=output,
                inputs=inputs,
                actor=actor,
                created_at=datetime.fromisoformat(
                    checkpoint.created_at.replace("Z", "+00:00")
                ),
                role=spec.kind,
            ),
        )
        graph.add((action, DCTERMS.type, Literal(spec.mode)))
        associate_plan(graph, project, action, actor, plan)
        facts = entity(
            graph, project, "checkpoint", (prepared.run_id, checkpoint.ordinal)
        )
        graph.add((facts, PROV.value, Literal(checkpoint.model_dump_json())))
        graph.add((facts, PROV.wasGeneratedBy, action))
        for reference in (
            *sources,
            *(results[producer] for producer in step.inputs.values()),
        ):
            graph.add((output, PROV.wasDerivedFrom, reference))
        _exchanges(graph, project, prepared.run_id, checkpoint, facts, action)
        results[step.id] = output
    return graph
