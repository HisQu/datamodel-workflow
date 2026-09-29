"""Render frozen modelling stages from typed inputs and prior artifacts."""

from __future__ import annotations

import json

from gta.completion import Message
from pydantic import BaseModel

from .engine import format_annotation_example
from .examples import format_model_example
from .context import AnnotationDraft
from .modelling_inputs import (
    ModellingInput, PreparedModellingRun, StageProposal, effective_example_groups,
    evidence_sources,
)
from .modelling_results import ModellingStageResult
from .pipelines import resolve_installed_pipeline
from .prompts import (
    PREPARED_ANNOTATIONS, PREPARED_CQS, PromptSet, PromptStage, prepare_prompt,
    render_messages,
    stage_placeholders,
)
from .saved_artifacts import external_producer
from .stages.artifacts import ABoxProposal, ModelCompletionProposal, SHACLProposal, TBoxProposal
from .stages.assessments import AssessmentProposal
from .stages.modelling import CQProposal, ModelProposal, PlanProposal, SourceDocument


def _values(inputs: ModellingInput) -> dict[str, str]:
    policy = (
        "Interpret only where strongly supported by these sources, and provide a rationale. "
        "Keep unresolved alternatives visible."
        if inputs.interpretation_allowed else
        "Use only explicit source statements and supplied context. Do not expand abbreviations, "
        "resolve coreference, guess identity, or add omitted entities, events or relations."
    )
    intent = inputs.intent
    if inputs.correction is not None:
        intent += "\n\nCurrent correction (takes precedence for this new attempt):\n" + inputs.correction
    if inputs.prior_proposal is not None:
        intent += "\n\nPrior draft for comparison, not an active instruction:\n" + json.dumps(
            inputs.prior_proposal.model_dump(mode="json"), ensure_ascii=False
        )
    schema_term_policy = (
        "\nExisting classes, properties and datatypes only: use declarations from the "
        "pinned base closure. Do not propose new schema terms. New source-grounded "
        "ABox individuals may still be proposed."
        if inputs.context_choice is not None
        and inputs.context_choice.schema_term_mode == "existing_only" else ""
    )
    return {
        "intent": intent,
        "sources": json.dumps([item.model_dump(mode="json") for item in inputs.sources], ensure_ascii=False),
        "guidelines": (
            f"{inputs.guidelines}\nWritable module: {inputs.target_module_path}\n"
            f"Writable shape file: {inputs.target_shapes_path or '(none)'}\n"
            f"Owned namespaces: {', '.join(inputs.owned_namespaces)}{schema_term_policy}"
        ),
        "datamodel.relevant": inputs.context_text,
        "interpretation_policy": policy,
    }


def material_source(
    inputs: ModellingInput, prompt_set: PromptSet, alias: str,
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


def render_modelling_stage_messages(
    prompt_set: PromptSet, stage: PromptStage, inputs: ModellingInput,
    values: dict[str, str], *, source_id: str | None = None,
    artifacts: dict[str, StageProposal | list[dict[str, object]]] | None = None,
) -> tuple[Message, ...]:
    """Render one executable stage from its exact frozen inputs and prior outputs."""
    if stage.parser == "verify_abox":
        return ()
    selected = dict(values)
    selected.update({
        f"material.{alias}": json.dumps(
            material_source(inputs, prompt_set, alias).model_dump(mode="json"),
            ensure_ascii=False,
        ) for alias in prompt_set.materials
    })
    if prompt_set.schema_version == 2:
        for port, producer_id in stage.inputs.items():
            if artifacts is None or producer_id not in artifacts:
                raise ValueError(f"stage input {port} lacks output from {producer_id}")
            artifact = artifacts[producer_id]
            selected[f"input.{port}"] = (
                json.dumps(artifact, ensure_ascii=False) if isinstance(artifact, list)
                else artifact.model_dump_json()
            )
    if stage.parser == "annotation":
        if source_id is None:
            raise ValueError("annotation stage needs one selected source")
        sections = next((item for item in inputs.annotation_sources
                         if item.source_id == source_id), None)
        if sections is None:
            raise ValueError("annotation sections are missing for the selected source")
        selected.update({
            "allowed_labels": ", ".join(sections.allowed_labels),
            "category_names": ", ".join(sections.category_names) or "(none)",
            "document.header": sections.header.text,
            "document.subentries": "\n".join(
                f'Subentry {index}: "{item.text}"'
                for index, item in enumerate(sections.subentries, 1)
            ) or "(No subentries)",
            "datamodel.relevant": inputs.context_text,
        })
    else:
        schemas: dict[str, type[BaseModel]] = {
            "cq": CQProposal, "plan": PlanProposal, "tbox": TBoxProposal,
            "abox": ABoxProposal, "shacl": SHACLProposal,
            "ai_review": AssessmentProposal,
        }
        schema_type = schemas.get(stage.parser)
        if schema_type is None:
            schema_type = (ModelCompletionProposal if {"tbox", "abox", "shacl"}
                           <= stage.inputs.keys() else ModelProposal)
        schema = schema_type.model_json_schema()
        selected["proposal_schema"] = json.dumps(schema, ensure_ascii=False)
    stage_markers = {marker for marker, _ in stage_placeholders(prompt_set, stage.id)}
    groups = effective_example_groups(inputs)
    used_tasks = {marker.partition(".")[2] for marker in stage_markers
                  if marker.startswith("examples.")}
    if "examples" in stage_markers:
        used_tasks.add("annotation")
    rendered_examples = {
        group.task: tuple(
            format_annotation_example(index, example) if group.task == "annotation"
            else format_model_example(index, example)
            for index, example in enumerate(group.examples, 1)
        )
        for group in groups
        if group.task in used_tasks
    }
    rendered = render_messages(
        prompt_set, stage.id, selected,
        examples=rendered_examples.get("annotation", ()), example_groups=rendered_examples,
    )
    return tuple(Message(role=role, content=content) for role, content in rendered)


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
    units: list[tuple[PromptStage, str | None]] = []
    for stage in stages:
        if stage.parser == "annotation":
            units.extend((stage, source.source_id) for source in prepared.inputs.sources)
        else:
            units.append((stage, None))
    return tuple(units)


def remember_modelling_result(
    prepared: PreparedModellingRun, stage: PromptStage,
    result: ModellingStageResult, results: list[ModellingStageResult],
    artifacts: dict[str, StageProposal | list[dict[str, object]]],
    values: dict[str, str],
) -> PlanProposal | None:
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
    values[f"stage.{stage.id}.output"] = (
        json.dumps(output, ensure_ascii=False) if isinstance(output, list)
        else output.model_dump_json()
    )
    return output if isinstance(output, PlanProposal) else None


def first_modelling_stage_messages(
    prepared: PreparedModellingRun,
) -> tuple[tuple[str | None, tuple[Message, ...]], ...]:
    """Preview only stage inputs available before any provider output exists."""
    prompt_set = prepare_prompt(prepared.prompt_yaml, prepared.prompt_source)
    first = resolve_installed_pipeline(prompt_set, "datamodel")[0]
    values = _values(prepared.inputs)
    artifacts = _initial_artifacts(prepared.inputs)
    source_ids = (tuple(source.source_id for source in prepared.inputs.sources)
                  if first.parser == "annotation" else (None,))
    return tuple((source_id, render_modelling_stage_messages(
        prompt_set, first, prepared.inputs, values, source_id=source_id,
        artifacts=artifacts,
    )) for source_id in source_ids)


def renderable_modelling_stage_messages(
    prepared: PreparedModellingRun,
) -> tuple[tuple[str, str | None, tuple[Message, ...]], ...]:
    """Preview every stage whose typed inputs need no provider output yet."""
    prompt_set = prepare_prompt(prepared.prompt_yaml, prepared.prompt_source)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    selected = stages if prompt_set.schema_version == 2 else stages[:1]
    values = _values(prepared.inputs)
    artifacts = _initial_artifacts(prepared.inputs)
    result: list[tuple[str, str | None, tuple[Message, ...]]] = []
    for stage in selected:
        if any(producer not in artifacts for producer in stage.inputs.values()):
            continue
        source_ids = (tuple(source.source_id for source in prepared.inputs.sources)
                      if stage.parser == "annotation" else (None,))
        for source_id in source_ids:
            result.append((stage.id, source_id, render_modelling_stage_messages(
                prompt_set, stage, prepared.inputs, values, source_id=source_id,
                artifacts=artifacts,
            )))
    return tuple(result)
