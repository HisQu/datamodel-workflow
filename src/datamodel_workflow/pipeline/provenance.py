"""Project frozen pipeline inputs and recorded checkpoints through PROV-O."""

from datetime import datetime

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.provenance.assertion_evidence import (
    RecordedAssertionArtifact,
    emit_assertion_provenance,
)
from datamodel_workflow.core.completion import CallRecord, RunnerFacts
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.content_hash import canonical_json
from datamodel_workflow.provenance.recorded_events import (
    RecordedEvent,
    associate_plan,
    document,
    emit_recorded_event,
    entity,
    identity_iri,
    person,
    software_agent,
)

from .models import Checkpoint, PreparedRun, SoftwareRevision
from .recording import portable_checkpoint, recorded_evidence_sources
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.steps.registry import StepRegistry

# Which recorded values make an agent a different actor. Everything else that
# shaped a result is a used entity; transport facts stay on the call record.
# Raising the schema changes identities of new records only; old runs rebuild
# from their own recorded values and keep their IRIs.
AGENT_IDENTITY_FIELDS = {
    1: {
        "dmw": ("version", "revision", "modified"),
        "model": (
            "provider",
            "connection_mode",
            "requested_model",
            "provider_model",
            "cli_name",
            "cli_version",
        ),
        "runner": ("connect_version", "device_id"),
    },
}
# Result kinds whose payload carries an ABox with per-assertion source evidence.
EVIDENCED_RESULTS = ("model", "extraction")
# The status a human or automatic decision sets on its target; nothing is deleted.
DECISION_STATUS = {
    "accept": "accepted",
    "change": "changes_requested",
    "reject": "rejected",
}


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
    models: tuple[URIRef, ...] = (),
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
        if index < len(checkpoint.calls):
            # Environment facts (GTA, SDK, request ID) are recorded, not identity.
            recorded["call"] = checkpoint.calls[index].model_dump(mode="json")
        if index < len(models):
            graph.add((exchange, PROV.wasAttributedTo, models[index]))
        graph.add((exchange, DCTERMS.type, Literal("model-exchange")))
        graph.add((exchange, PROV.value, Literal(canonical_json(recorded))))
        graph.add((exchange, PROV.wasGeneratedBy, action))
        graph.add((exchange, PROV.wasDerivedFrom, facts))


def _agent_identity(
    role: str, schema: int, values: dict[str, object]
) -> dict[str, object]:
    """Existing field-table versions remain unchanged when a new schema is added."""
    return {
        "schema": schema,
        "role": role,
        **{name: values.get(name) for name in AGENT_IDENTITY_FIELDS[schema][role]},
    }


def dmw_identity(software: SoftwareRevision | None) -> dict[str, object]:
    return _agent_identity(
        "dmw",
        software.identity_schema if software is not None else 1,
        software.model_dump() if software is not None else {},
    )


def model_identity(call: CallRecord) -> dict[str, object]:
    client = call.client
    return _agent_identity(
        "model",
        call.identity_schema,
        {
            **call.model_dump(),
            "cli_name": client.cli_name if client is not None else None,
            "cli_version": client.cli_version if client is not None else None,
        },
    )


def _runner_agent(
    graph: Graph, project: str, runner: RunnerFacts, schema: int
) -> URIRef:
    return software_agent(
        graph,
        project,
        _agent_identity("runner", schema, runner.model_dump()),
        f"DMW Connect {runner.connect_version or 'unknown version'} ({runner.device_id})",
    )


def _dmw_agent(graph: Graph, project: str, software: SoftwareRevision | None) -> URIRef:
    version = software.version if software and software.version else "unknown version"
    if software is not None and software.revision is not None:
        revision = software.revision[:12] + ("+modified" if software.modified else "")
    else:
        revision = "unknown revision"
    return software_agent(
        graph, project, dmw_identity(software), f"DMW {version} ({revision})"
    )


def _model_agent(graph: Graph, project: str, call: CallRecord) -> URIRef:
    reported = call.provider_model or f"{call.requested_model}, reported model unknown"
    client = call.client
    cli = (
        f", {client.cli_name} {client.cli_version or 'unknown version'}"
        if client is not None and client.cli_name
        else ""
    )
    label = f"{call.provider} {reported} ({call.connection_mode}{cli})"
    return software_agent(graph, project, model_identity(call), label)


def _delegate(
    graph: Graph, project: str, delegate: URIRef, responsible: URIRef, action: URIRef
) -> None:
    """Delegation for one activity only; a bare actedOnBehalfOf would be global."""
    node = identity_iri(
        project, "delegation", (str(delegate), str(responsible), str(action))
    )
    graph.add((node, RDF.type, PROV.Delegation))
    graph.add((delegate, PROV.qualifiedDelegation, node))
    graph.add((node, PROV.agent, responsible))
    graph.add((node, PROV.hadActivity, action))


def _generation_settings(graph: Graph, project: str, call: CallRecord) -> URIRef:
    """The settings actually sent, content-addressed so equal settings collapse."""
    sent = call.sampling
    values = {
        "max_output_tokens": call.max_output_tokens,
        "temperature": sent.temperature if sent is not None else None,
        "top_p": sent.top_p if sent is not None else None,
        "source": sent.source if sent is not None else "unreported",
    }
    settings = entity(graph, project, "generation-settings", values)
    graph.add((settings, DCTERMS.type, Literal("generation-settings")))
    graph.add((settings, PROV.value, Literal(canonical_json(values))))
    return settings


def _recorded_calls(
    prepared: PreparedRun, checkpoint: Checkpoint
) -> tuple[CallRecord, ...]:
    """Recorded call facts; older checkpoints fall back to the frozen selection."""
    if checkpoint.calls:
        return checkpoint.calls
    selection = prepared.selection
    if not checkpoint.usage_by_call or selection is None:
        return ()
    return tuple(
        CallRecord(
            provider=selection.provider,
            connection_mode=selection.connection_mode,
            requested_model=selection.model,
            max_output_tokens=prepared.limits.max_output_tokens,
        )
        for _ in checkpoint.usage_by_call
    )


def _software_actors(
    graph: Graph,
    project: str,
    prepared: PreparedRun,
    checkpoint: Checkpoint,
    action: URIRef,
    dmw: URIRef,
) -> tuple[URIRef, ...]:
    """The recorded call delegates through its Connect runner when one was observed."""
    _delegate(
        graph, project, dmw, person(graph, project, prepared.scope.owner_id), action
    )
    models = []
    for call in _recorded_calls(prepared, checkpoint):
        model = _model_agent(graph, project, call)
        graph.add((action, PROV.wasAssociatedWith, model))
        responsible = dmw
        if call.runner is not None:
            responsible = _runner_agent(
                graph, project, call.runner, call.identity_schema
            )
            graph.add((action, PROV.wasAssociatedWith, responsible))
            _delegate(graph, project, responsible, dmw, action)
        _delegate(graph, project, model, responsible, action)
        graph.add((action, PROV.used, _generation_settings(graph, project, call)))
        models.append(model)
    return tuple(models)


def _assertions(
    graph: Graph,
    project: str,
    sources: tuple[SourceDocument, ...],
    result: StepResult,
    registry: StepRegistry,
    output: URIRef,
    action: URIRef,
) -> None:
    if result.reference.kind not in EVIDENCED_RESULTS:
        return
    value = registry.codec(result.reference.kind).decode(result)
    abox, evidence = getattr(value, "abox", None), getattr(value, "evidence", None)
    if not isinstance(abox, str) or not abox.strip() or not evidence:
        return
    emit_assertion_provenance(
        graph,
        RecordedAssertionArtifact(
            project_id=project,
            output=output,
            action=action,
            abox=abox,
            evidence=tuple(evidence),
            sources=sources,
        ),
    )


def _status(
    graph: Graph,
    project: str,
    result: StepResult,
    registry: StepRegistry,
    action: URIRef,
    results: dict[str, StepResult],
    run_id: str,
) -> None:
    """Record the status a decision sets on its target as its own entity.

    Nothing earlier is changed or removed, so the history stays monotone.
    """
    kind = result.reference.kind
    if kind not in ("decision", "accepted"):
        return
    value = registry.codec(kind).decode(result)
    target = getattr(value, "target", None)
    decision = getattr(value, "decision", "accept")
    status = DECISION_STATUS.get(decision)
    if target is None or status is None:
        return
    recorded = {"status": status, "target_sha256": target.sha256}
    node = entity(graph, project, "assertion-status", (str(action), recorded))
    graph.add((node, DCTERMS.type, Literal("assertion-status")))
    graph.add((node, PROV.value, Literal(canonical_json(recorded))))
    graph.add((node, PROV.wasGeneratedBy, action))
    target_result = next(
        (item for item in results.values() if item.reference == target), None
    )
    if target_result is not None:
        target_entity = _result(graph, project, target_result, registry, run_id)
        graph.add((node, PROV.wasDerivedFrom, target_entity))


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
    recorded_results = dict(prepared.bound_inputs)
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
            else _dmw_agent(graph, project, checkpoint.software)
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
        models = (
            _software_actors(graph, project, prepared, checkpoint, action, actor)
            if checkpoint.actor_mode == "software"
            else ()
        )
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
        _exchanges(graph, project, prepared.run_id, checkpoint, facts, action, models)
        if checkpoint.result is not None:
            _assertions(
                graph,
                project,
                recorded_evidence_sources(
                    prepared, checkpoints[: checkpoint.ordinal + 1]
                ),
                checkpoint.result,
                registry,
                output,
                action,
            )
            _status(
                graph,
                project,
                checkpoint.result,
                registry,
                action,
                recorded_results,
                prepared.run_id,
            )
            recorded_results[step.id] = checkpoint.result
        results[step.id] = output
    return graph
