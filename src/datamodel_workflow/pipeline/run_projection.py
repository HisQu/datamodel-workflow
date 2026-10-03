"""Read-only node progress derived from frozen preparation and recorded facts."""

from dataclasses import dataclass
from typing import Literal
from pydantic import TypeAdapter

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.completion import CallRecord
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.steps.kinds.human import AcceptedRecord, Decision
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.steps.registry import StepRegistry
from datamodel_workflow.datamodel.validation.check_outcome import CheckEvidence
from .models import Checkpoint, RecordedRun, SoftwareRevision
from .recording import verified_recorded_results
from .recipe_graph import GraphEdge, recipe_graph
from .recipe_graph_inputs import GraphInputNode
from .recipes import resolve_output_type

NodeStatus = Literal[
    "queued",
    "running",
    "needs_input",
    "completed",
    "accepted",
    "rejected",
    "changes_requested",
    "failed",
    "cancelled",
    "blocked",
    "unknown",
]
RunStatus = Literal[
    "queued", "running", "paused", "complete", "invalid", "failed", "cancelled", "draft"
]


@dataclass(frozen=True)
class RunEvents:
    """Already recorded orchestration facts, supplied by the owning read adapter."""

    status: str | None
    pending_step_id: str | None = None
    human_inputs: tuple[HumanInput, ...] = ()
    reason: str | None = None


class RunNode(FrozenModel):
    node_type: Literal["function"] = "function"
    id: str
    ordinal: int
    kind: str
    mode: Literal["ai", "computed", "human"]
    automatic_when_valid: bool
    output_type: str
    status: NodeStatus
    output: ArtifactRef | None
    actor_id: str | None
    actor_mode: Literal["person", "software"] | None
    calls: tuple[CallRecord, ...]
    software: SoftwareRevision | None
    action: HumanInput | None
    awaiting_actor_id: str | None
    report: StageReport | None
    check_evidence: CheckEvidence | None
    created_at: str | None
    reason: str | None


class RunInputNode(GraphInputNode):
    """A frozen run input, with no executable progress or actor attribution."""

    status: Literal["frozen"] = "frozen"


class RunNodes(FrozenModel):
    run_id: str
    input_sha256: str
    recipe_sha256: str
    status: RunStatus | None
    reason: str | None
    pending_step_id: str | None
    selection: CompletionSelection | None
    nodes: tuple[RunNode, ...]
    inputs: tuple[RunInputNode, ...]
    edges: tuple[GraphEdge, ...]


def _checkpoint_status(checkpoint: Checkpoint, registry: StepRegistry) -> NodeStatus:
    if checkpoint.result is None or not checkpoint.report.valid:
        return "failed"
    value = registry.codec(checkpoint.result.reference.kind).decode(checkpoint.result)
    if isinstance(value, AcceptedRecord):
        return "accepted"
    if isinstance(value, Decision):
        outcomes: dict[str, NodeStatus] = {
            "accept": "completed",
            "change": "changes_requested",
            "reject": "rejected",
        }
        return outcomes[value.decision]
    return "completed"


def _unfinished_status(status: str | None, *, current: bool) -> NodeStatus:
    if status in {"complete", "invalid", "failed", "cancelled"}:
        if current and status in {"failed", "cancelled"}:
            return "failed" if status == "failed" else "cancelled"
        return "blocked"
    if not current:
        return "queued"
    states: dict[str | None, NodeStatus] = {
        "queued": "queued",
        "running": "running",
        "paused": "needs_input",
        "draft": "needs_input",
    }
    return states.get(status, "unknown")


def project_run_nodes(
    recorded: RecordedRun, registry: StepRegistry, events: RunEvents
) -> RunNodes:
    """Project the recorded attempt without consulting installed recipe definitions."""
    prepared = recorded.prepared
    verified_recorded_results(recorded, registry)
    graph = recipe_graph(prepared.recipe, registry, prepared=prepared)
    inputs = tuple(
        RunInputNode(
            id=node.id,
            output=node.output,
            config=node.config,
            recipe_path=node.recipe_path,
        )
        for node in graph.nodes
        if isinstance(node, GraphInputNode)
    )
    checkpoints = {item.step_id: item for item in recorded.checkpoints}
    actions = {item.step_id: item for item in events.human_inputs}
    types = {
        name: value.reference.kind for name, value in prepared.bound_inputs.items()
    }
    external_types = {
        **prepared.recipe.external_inputs,
        **{name.removeprefix("external."): value for name, value in types.items()},
    }
    nodes = []
    pending = events.pending_step_id
    if pending is not None and (
        len(recorded.checkpoints) >= len(prepared.steps)
        or prepared.steps[len(recorded.checkpoints)].id != pending
    ):
        raise IntegrityViolation(
            "Pending step differs from the recorded checkpoint prefix"
        )
    for ordinal, step in enumerate(prepared.steps):
        spec = registry.get(step.kind)
        mode = "human" if step.id in prepared.automation.human_steps else spec.mode
        output_type = resolve_output_type(step, spec, types, external_types)
        types[step.id] = output_type
        checkpoint = checkpoints.get(step.id)
        current = ordinal == len(recorded.checkpoints)
        status = (
            _checkpoint_status(checkpoint, registry)
            if checkpoint is not None
            else _unfinished_status(events.status, current=current)
        )
        if current and events.status == "paused" and pending is None:
            pending = step.id
        awaiting = status == "needs_input" and mode == "human" and step.id == pending
        nodes.append(
            RunNode(
                id=step.id,
                ordinal=ordinal,
                kind=step.kind,
                mode=mode,
                automatic_when_valid=spec.accepts_automatically
                and prepared.automation.automatic_acceptance,
                output_type=output_type,
                status=status,
                output=checkpoint.result.reference
                if checkpoint and checkpoint.result
                else None,
                actor_id=checkpoint.actor_id if checkpoint else None,
                actor_mode=checkpoint.actor_mode if checkpoint else None,
                calls=checkpoint.calls if checkpoint else (),
                software=checkpoint.software if checkpoint else None,
                action=checkpoint.action if checkpoint else actions.get(step.id),
                awaiting_actor_id=prepared.scope.owner_id if awaiting else None,
                report=checkpoint.report if checkpoint else None,
                check_evidence=checkpoint.check_evidence if checkpoint else None,
                created_at=checkpoint.created_at if checkpoint else None,
                reason=events.reason if current and checkpoint is None else None,
            )
        )
    return RunNodes(
        run_id=prepared.run_id,
        input_sha256=prepared.input_sha256,
        recipe_sha256=prepared.recipe_sha256,
        status=TypeAdapter(RunStatus | None).validate_python(events.status),
        reason=events.reason,
        pending_step_id=pending,
        selection=prepared.selection,
        nodes=tuple(nodes),
        inputs=inputs,
        edges=graph.edges,
    )
