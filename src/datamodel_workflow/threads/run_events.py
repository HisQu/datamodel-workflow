"""Normalize one attempt's existing orchestration events for pure run reads."""

from datamodel_workflow.pipeline.run_projection import RunEvents
from datamodel_workflow.pipeline.models import RecordedRun
from datamodel_workflow.core.errors import IntegrityViolation
from .pipeline import (
    HumanBody,
    HumanInputsBody,
    CheckpointBody,
    PreparedBody,
    RecipeThread,
    StatusBody,
)


def recorded_run_prefix(thread: RecipeThread, recorded: RecordedRun) -> RecordedRun:
    """Keep the read snapshot's exact prefix if the worker appends during blob reads."""
    ordinals = tuple(
        item.body.ordinal
        for item in thread.items
        if isinstance(item.body, CheckpointBody)
        and item.body.run_id == recorded.prepared.run_id
    )
    if ordinals != tuple(range(len(ordinals))) or len(recorded.checkpoints) < len(
        ordinals
    ):
        raise IntegrityViolation(
            "Recorded run prefix differs from the thread read snapshot"
        )
    return recorded.model_copy(
        update={"checkpoints": recorded.checkpoints[: len(ordinals)]}
    )


def recorded_run_events(thread: RecipeThread, run_id: str) -> RunEvents:
    active = False
    status = None
    reason = None
    inputs = []
    for item in thread.items:
        body = item.body
        if isinstance(body, PreparedBody):
            if active:
                break
            active = body.run_id == run_id
        if not active:
            continue
        if isinstance(body, StatusBody):
            status, reason = body.status, body.reason
        if isinstance(body, HumanBody) and body.run_id == run_id:
            inputs.append(body.input)
        if isinstance(body, HumanInputsBody) and body.run_id == run_id:
            inputs.extend(body.inputs)
    current = thread.prepared is not None and thread.prepared.run_id == run_id
    return RunEvents(
        status=thread.status if current else status,
        pending_step_id=thread.pending_step_id if current else None,
        human_inputs=tuple(inputs),
        reason=reason if not current or status == thread.status else None,
    )
