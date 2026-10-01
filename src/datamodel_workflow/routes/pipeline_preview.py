"""Current harness view of the exact frozen generic preparation."""

from datamodel_workflow.generation.token_accounting import estimated_request_tokens
from datamodel_workflow.pipeline.catalogue import LEGACY_TASKS
from datamodel_workflow.pipeline.context import render
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.threads.run_preview import (
    PreviewContext,
    PreviewMessage,
    PreviewPrompt,
    PreviewStage,
    WorkflowPreview,
)


def prepared_preview(prepared: PreparedRun) -> WorkflowPreview:
    stages = []
    for step in prepared.steps:
        ready = all(binding.startswith("external.") for binding in step.inputs.values())
        inputs = (
            {
                port: prepared.bound_inputs[binding]
                for port, binding in step.inputs.items()
            }
            if ready
            else {}
        )
        messages = render(step, inputs) if ready else ()
        stages.append(
            PreviewStage(
                stage_id=step.id,
                parser=step.kind,
                depends_on=list(step.inputs.values()),
                inputs=step.inputs,
                status="ready" if ready else "awaiting_output",
                messages=[
                    PreviewMessage(role=message.role, content=message.content or "")
                    for message in messages
                ]
                if ready
                else None,
                estimated_prompt_tokens=estimated_request_tokens(tuple(messages))
                if messages
                else None,
                tools=list(step.tools),
            )
        )
    return WorkflowPreview.model_validate(
        {
            "task": LEGACY_TASKS[prepared.recipe.id],
            "prepared_input_sha256": prepared.input_sha256,
            "prompt": PreviewPrompt(
                source=prepared.recipe.source,
                sha256=prepared.recipe_sha256,
                set_id=prepared.recipe.id,
            ),
            "selection": prepared.selection,
            "sources": [source.document for source in prepared.documents],
            "examples": [],
            "example_actual_count": 0,
            "example_sources": [],
            "example_selection_reason": None,
            "example_selection_warnings": [],
            "context": PreviewContext(
                identity_sha256=prepared.input_sha256,
                knowledge_mode="full",
                interpretation_allowed=None,
            ),
            "stages": stages,
        }
    )
