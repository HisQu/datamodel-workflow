"""Render frozen modelling stages from typed inputs and prior artifacts."""

from __future__ import annotations

import json

from gta.completion import Message
from pydantic import BaseModel
from ..errors import IntegrityViolation, InvalidRequest

from .engine import format_annotation_example
from .examples import EXAMPLE_TASKS, ExampleTask, format_model_example
from .context import AnnotationDraft
from .modelling_inputs import (
    AnnotationSourceInput, ModellingInput, PreparedModellingRun, ResolvedAnnotationFormat, ResolvedPromptInputs, ResolvedStageInputs, StageProposal,
    evidence_sources,
    prepared_prompt_set, prepared_workflow,
)
from .modelling_results import ModellingStageResult
from .prompts import (
    PREPARED_ANNOTATIONS, PREPARED_CQS, PromptDefinition, PromptStage,
    empty_example_text, render_messages,
    stage_placeholders,
)
from .saved_artifacts import external_producer
from .stages.artifacts import ABoxProposal, ModelCompletionProposal, SHACLProposal, TBoxProposal
from .stages.assessments import AssessmentProposal
from .stages.modelling import CQProposal, ModelProposal, PlanProposal, SourceDocument


def _values(inputs: ModellingInput) -> dict[str, str]:
    return {
        "intent": inputs.intent,
        "sources": json.dumps([item.model_dump(mode="json") for item in inputs.sources], ensure_ascii=False),
        "guidelines": inputs.guidelines,
        "datamodel.relevant": inputs.context_text,
        "workflow_context": json.dumps({
            "correction": inputs.correction,
            "prior_proposal": inputs.prior_proposal.model_dump(mode="json") if inputs.prior_proposal else None,
            "interpretation_allowed": inputs.interpretation_allowed,
            "schema_term_mode": inputs.context_choice.schema_term_mode if inputs.context_choice else None,
            "writable_module": inputs.target_module_path,
            "writable_shapes": inputs.target_shapes_path,
            "owned_namespaces": inputs.owned_namespaces,
        }, ensure_ascii=False),
    }


def material_source(
    inputs: ModellingInput, prompt_set: PromptDefinition, alias: str,
) -> SourceDocument:
    """Resolve a saved alias only to its exact frozen primary or reference revision."""
    try:
        reference = prompt_set.materials[alias]
    except KeyError as error:
        raise ValueError(f"unknown prompt material: {alias}") from error
    source = next((item for item in evidence_sources(inputs)
                   if item.document == reference), None)
    if source is None:
        raise ValueError(f"prompt material {alias} lacks its exact prepared revision")
    return source


def _annotation_format(sections: AnnotationSourceInput) -> ResolvedAnnotationFormat:
    return ResolvedAnnotationFormat(
        subentry_prefixes=tuple(f'Subentry {index}: "' for index in range(1, len(sections.subentries) + 1)),
        subentry_suffix='"', subentry_separator="\n", empty_subentries="(No subentries)",
    )


def _annotation_text_values(sections: AnnotationSourceInput, layout: ResolvedAnnotationFormat) -> dict[str, str]:
    if len(layout.subentry_prefixes) != len(sections.subentries):
        raise IntegrityViolation("The frozen annotation prompt differs from its source sections")
    return {"document.header": sections.header.text,
            "document.subentries": layout.subentry_separator.join(
                prefix + section.text + layout.subentry_suffix
                for prefix, section in zip(layout.subentry_prefixes, sections.subentries, strict=True)
            ) if sections.subentries else layout.empty_subentries}


def _stage_values(stage: PromptStage, inputs: ModellingInput, source_id: str | None) -> dict[str, str]:
    if stage.parser == "verify_abox":
        return {}
    if stage.parser == "annotation":
        sections = next((item for item in inputs.annotation_sources if item.source_id == source_id), None)
        if sections is None:
            raise ValueError("annotation sections are missing for the selected source")
        return {
            "allowed_labels": ", ".join(sections.allowed_labels),
            "category_names": ", ".join(sections.category_names) or "(none)",
            **_annotation_text_values(sections, _annotation_format(sections)),
        }
    schemas: dict[str, type[BaseModel]] = {
        "cq": CQProposal, "plan": PlanProposal, "tbox": TBoxProposal,
        "abox": ABoxProposal, "shacl": SHACLProposal, "ai_review": AssessmentProposal,
    }
    schema_type = schemas.get(stage.parser)
    if schema_type is None:
        schema_type = (ModelCompletionProposal if {"tbox", "abox", "shacl"} <= stage.inputs.keys()
                       else ModelProposal)
    return {"proposal_schema": json.dumps(schema_type.model_json_schema(), ensure_ascii=False)}


def _example_values(prompt_set: PromptDefinition, inputs: ModellingInput) -> dict[ExampleTask, tuple[str, ...]]:
    markers = {name for stage in prompt_set.stages for name, _ in stage_placeholders(prompt_set, stage.id)}
    tasks = {task for task in EXAMPLE_TASKS if f"examples.{task}" in markers
             or task == "annotation" and "examples" in markers}
    groups = {group.task: group.examples for group in inputs.example_groups}
    return {task: tuple(
        format_annotation_example(index, example) if task == "annotation"
        else format_model_example(index, example)
        for index, example in enumerate(groups.get(task, ()), 1)
    ) for task in tasks}


def freeze_modelling_prompt_inputs(
    prompt_set: PromptDefinition, inputs: ModellingInput,
) -> ResolvedPromptInputs:
    """Freeze each formatted static value once; stage outputs remain typed bindings."""
    common = _values(inputs)
    common.update({f"material.{alias}": json.dumps(
        material_source(inputs, prompt_set, alias).model_dump(mode="json"), ensure_ascii=False,
    ) for alias in prompt_set.materials})
    return ResolvedPromptInputs(
        common_values=common, example_groups=_example_values(prompt_set, inputs),
        example_fallbacks={name: empty_example_text(name)
                          for stage in prompt_set.stages for name, _ in stage_placeholders(prompt_set, stage.id)
                          if name == "examples" or name.startswith("examples.")},
        units=tuple(_freeze_stage_inputs(stage, inputs, source_id)
            for stage in prompt_set.stages
            for source_id in (tuple(item.source_id for item in inputs.sources)
                              if stage.parser == "annotation" else (None,))),
    )


def _freeze_stage_inputs(stage: PromptStage, inputs: ModellingInput, source_id: str | None) -> ResolvedStageInputs:
    values = _stage_values(stage, inputs, source_id)
    if stage.parser != "annotation":
        return ResolvedStageInputs(stage_id=stage.id, source_id=source_id, values=values)
    values.pop("document.header")
    values.pop("document.subentries")
    sections = next(item for item in inputs.annotation_sources if item.source_id == source_id)
    return ResolvedStageInputs(stage_id=stage.id, source_id=source_id, values=values,
                              annotation_format=_annotation_format(sections))


def _recorded_annotation_values(unit: ResolvedStageInputs, inputs: ModellingInput) -> dict[str, str]:
    layout = unit.annotation_format
    if layout is None:
        return {}
    sections = next((item for item in inputs.annotation_sources if item.source_id == unit.source_id), None)
    if sections is None:
        raise IntegrityViolation("The frozen annotation prompt differs from its source sections")
    return _annotation_text_values(sections, layout)


def _artifact_values(
    stage: PromptStage, artifacts: dict[str, StageProposal | list[dict[str, object]]] | None,
) -> dict[str, str]:
    values = {}
    for port, producer_id in stage.inputs.items():
        if artifacts is None or producer_id not in artifacts:
            raise ValueError(f"stage input {port} lacks output from {producer_id}")
        artifact = artifacts[producer_id]
        values[f"input.{port}"] = (json.dumps(artifact, ensure_ascii=False) if isinstance(artifact, list)
                                   else artifact.model_dump_json())
    return values


def _render_stage(
    prompt_set: PromptDefinition, stage: PromptStage, values: dict[str, str],
    examples: dict[ExampleTask, tuple[str, ...]],
    example_fallbacks: dict[str, str] | None = None,
) -> tuple[Message, ...]:
    rendered = render_messages(
        prompt_set, stage.id, values, examples=examples.get("annotation", ()),
        example_groups=examples,
        example_fallbacks=example_fallbacks,
    )
    return tuple(Message(role=role, content=content) for role, content in rendered)


def render_modelling_stage_messages(
    prompt_set: PromptDefinition, stage: PromptStage, inputs: ModellingInput,
    values: dict[str, str], *, source_id: str | None = None,
    artifacts: dict[str, StageProposal | list[dict[str, object]]] | None = None,
) -> tuple[Message, ...]:
    """Preparation-only rendering from typed input facts and supplied artifacts."""
    if stage.parser == "verify_abox":
        return ()
    selected = {**values, **_stage_values(stage, inputs, source_id), **_artifact_values(stage, artifacts)}
    selected.update({f"material.{alias}": json.dumps(
        material_source(inputs, prompt_set, alias).model_dump(mode="json"), ensure_ascii=False,
    ) for alias in prompt_set.materials})
    return _render_stage(prompt_set, stage, selected, _example_values(prompt_set, inputs))


def render_prepared_modelling_stage_messages(
    prepared: PreparedModellingRun, stage: PromptStage, *, source_id: str | None = None,
    artifacts: dict[str, StageProposal | list[dict[str, object]]] | None = None,
) -> tuple[Message, ...]:
    """Render saved static inserts and exact artifact ports without current builders."""
    workflow = prepared_workflow(prepared)
    frozen = workflow.rendered_inputs
    if frozen is None or workflow.input_sha256 is None:
        raise InvalidRequest("This saved attempt has no frozen prompt inputs. Prepare a new attempt before running it.")
    if stage.parser == "verify_abox":
        return ()
    unit = next(item for item in frozen.units
                if (item.stage_id, item.source_id) == (stage.id, source_id))
    values = {**frozen.common_values, **unit.values, **_recorded_annotation_values(unit, prepared.inputs),
              **_artifact_values(stage, artifacts)}
    return _render_stage(workflow.prompt_set, stage, values, frozen.example_groups, frozen.example_fallbacks)


def _initial_artifacts(
    inputs: ModellingInput,
) -> dict[str, StageProposal | list[dict[str, object]]]:
    """Seed exact selected outputs for preview and execution alike."""
    artifacts: dict[str, StageProposal | list[dict[str, object]]] = {}
    if inputs.selected_cqs is not None:
        artifacts[PREPARED_CQS] = inputs.selected_cqs.proposal
    if inputs.selected_annotations:
        artifacts[PREPARED_ANNOTATIONS] = [{
            "source_id": item.source_id,
            "document": item.document.model_dump(mode="json"),
            "annotation": item.draft.model_dump(mode="json"),
        } for item in inputs.selected_annotations]
    for item in inputs.selected_artifacts:
        artifacts[external_producer(item.alias)] = item.proposal
    return artifacts


def modelling_execution_units(
    prepared: PreparedModellingRun, stages: tuple[PromptStage, ...],
) -> tuple[tuple[PromptStage, str | None], ...]:
    """Expand per-source annotation work in the frozen recipe order."""
    workflow = prepared_workflow(prepared)
    by_id = {stage.id: stage for stage in workflow.stages}
    return tuple((by_id[stage_id], source_id) for stage_id, source_id in workflow.execution_units)


def remember_modelling_result(
    prepared: PreparedModellingRun, stage: PromptStage,
    result: ModellingStageResult, results: list[ModellingStageResult],
    artifacts: dict[str, StageProposal | list[dict[str, object]]],
) -> None:
    """Record one successful result and expose completed stage output to consumers."""
    if not result.report.valid or result.proposal is None:
        raise ValueError("only a complete valid result can feed later stages")
    results.append(result)
    output: StageProposal | list[dict[str, object]]
    if stage.parser == "annotation":
        source_results = [item for item in results if item.stage_id == stage.id]
        if len(source_results) < len(prepared.inputs.sources):
            return None
        annotations: list[dict[str, object]] = []
        for source, item in zip(prepared.inputs.sources, source_results, strict=True):
            if item.source_id != source.source_id or not isinstance(item.proposal, AnnotationDraft):
                raise ValueError("completed annotation source differs from frozen order")
            annotations.append({
                "source_id": source.source_id,
                "document": source.document.model_dump(mode="json"),
                "annotation": item.proposal.model_dump(mode="json"),
            })
        output = annotations
    else:
        if isinstance(result.proposal, AnnotationDraft):
            raise ValueError("non-annotation stage returned an annotation draft")
        output = result.proposal
    artifacts[stage.id] = output



def first_modelling_stage_messages(
    prepared: PreparedModellingRun,
) -> tuple[tuple[str | None, tuple[Message, ...]], ...]:
    """Preview only stage inputs available before any provider output exists."""
    prompt_set = prepared_prompt_set(prepared)
    first = prompt_set.stages[0]
    artifacts = _initial_artifacts(prepared.inputs)
    source_ids = (tuple(source.source_id for source in prepared.inputs.sources)
                  if first.parser == "annotation" else (None,))
    return tuple((source_id, render_prepared_modelling_stage_messages(
        prepared, first, source_id=source_id,
        artifacts=artifacts,
    )) for source_id in source_ids)


def renderable_modelling_stage_messages(
    prepared: PreparedModellingRun,
) -> tuple[tuple[str, str | None, tuple[Message, ...]], ...]:
    """Preview every stage whose typed inputs need no provider output yet."""
    prompt_set = prepared_prompt_set(prepared)
    stages = prompt_set.stages
    artifacts = _initial_artifacts(prepared.inputs)
    result: list[tuple[str, str | None, tuple[Message, ...]]] = []
    for stage in stages:
        if any(producer not in artifacts for producer in stage.inputs.values()):
            continue
        source_ids = (tuple(source.source_id for source in prepared.inputs.sources)
                      if stage.parser == "annotation" else (None,))
        for source_id in source_ids:
            result.append((stage.id, source_id, render_prepared_modelling_stage_messages(
                prepared, stage, source_id=source_id,
                artifacts=artifacts,
            )))
    return tuple(result)
