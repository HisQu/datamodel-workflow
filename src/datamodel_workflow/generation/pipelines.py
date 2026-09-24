"""Resolve the two installed prompt recipes before provider execution.

PromptSet remains the sole ordered stage definition. These checks describe only
the consumers that can execute it today; they do not create a second pipeline
configuration or a general graph runner.
"""

from __future__ import annotations

from typing import Literal

from .prompts import PromptSet, PromptStage, placeholders


def _markers(stage: PromptStage) -> set[str]:
    return {
        source for message in stage.messages
        for source, _ in placeholders(message.template)
    }


def _require_annotation_sources(stage: PromptStage) -> None:
    if not {"intent", "allowed_labels", "guidelines", "document.header",
            "document.subentries"} <= _markers(stage):
        raise ValueError("annotation prompt lacks source sections or allowed labels")


def resolve_installed_pipeline(
    prompt_set: PromptSet, task: Literal["annotation", "datamodel", "extraction"],
) -> tuple[PromptStage, ...]:
    """Validate executable bindings and return the prompt's original stage order."""
    stages = prompt_set.stages
    if task == "extraction":
        if (
            len(stages) != 1 or stages[0].id != "extract"
            or stages[0].parser != "extract" or stages[0].tools
            or stages[0].depends_on
        ):
            raise ValueError("extraction needs one extract stage without tools or dependencies")
        if not {"intent", "sources", "datamodel.relevant", "frozen_constraints",
                "proposal_schema"} <= _markers(stages[0]):
            raise ValueError("extraction prompt lacks source, frozen contract or output schema")
        return stages
    if task == "annotation":
        if (
            len(stages) != 1 or stages[0].id != "annotate"
            or stages[0].parser != "annotation" or stages[0].tools
            or stages[0].depends_on
        ):
            raise ValueError(
                "annotation engine supports one annotate stage without tools or dependencies"
            )
        _require_annotation_sources(stages[0])
        return stages

    if task != "datamodel":
        raise ValueError("unsupported installed pipeline task")
    from .request_tools import tool_definitions

    annotation = stages[0] if stages[0].parser == "annotation" else None
    remaining = stages[1:] if annotation else stages
    if not 2 <= len(remaining) <= 4:
        raise ValueError("modelling needs one plan and one to three model stages")
    first, *models = remaining
    if first.parser != "plan" or first.depends_on != ((annotation.id,) if annotation else ()):
        raise ValueError("plan dependencies must match the configured annotation stage")
    if annotation:
        if annotation.depends_on or annotation.tools:
            raise ValueError("annotation stage cannot use dependencies or request tools")
        if f"stage.{annotation.id}.output" not in _markers(first):
            raise ValueError("plan stage must consume configured source annotations")
    for stage in models:
        if stage.parser != "model" or first.id not in stage.depends_on:
            raise ValueError("every model stage must depend on the proposed plan")
        if f"stage.{first.id}.output" not in _markers(stage):
            raise ValueError("model stages must consume their proposed questions")
    for stage in stages:
        tool_definitions(tuple(stage.tools))
        markers = _markers(stage)
        if stage.parser == "annotation":
            _require_annotation_sources(stage)
        elif not {"intent", "sources", "guidelines", "datamodel.relevant",
                  "interpretation_policy", "proposal_schema"} <= markers:
            raise ValueError(
                "modelling prompts must include intent, sources, model, guidelines, policy and output schema"
            )
    return stages
