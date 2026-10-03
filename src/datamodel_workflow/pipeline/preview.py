"""Render only model messages whose exact input results are already available."""

from typing import Literal

from datamodel_workflow.core.completion import Message
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.steps.registry import StepRegistry

from .context import render
from .models import PreparedRun


class StepPreview(FrozenModel):
    step_id: str
    kind: str
    mode: Literal["ai", "computed", "human"]
    status: Literal["ready", "awaiting_output", "no_model_call"]
    awaiting_inputs: tuple[str, ...] = ()
    messages: tuple[Message, ...] = ()


def rendered_steps(
    prepared: PreparedRun, registry: StepRegistry
) -> tuple[StepPreview, ...]:
    """Use execution's renderer; unavailable intermediate results stay explicit."""
    previews = []
    for step in prepared.steps:
        mode = registry.get(step.kind).mode
        awaiting = tuple(
            binding
            for binding in step.inputs.values()
            if binding not in prepared.bound_inputs
        )
        messages = (
            render(
                step,
                {
                    port: prepared.bound_inputs[binding]
                    for port, binding in step.inputs.items()
                },
            )
            if mode == "ai" and not awaiting
            else ()
        )
        previews.append(
            StepPreview(
                step_id=step.id,
                kind=step.kind,
                mode=mode,
                status="awaiting_output"
                if awaiting
                else "ready"
                if mode == "ai"
                else "no_model_call",
                awaiting_inputs=awaiting,
                messages=messages,
            )
        )
    return tuple(previews)
