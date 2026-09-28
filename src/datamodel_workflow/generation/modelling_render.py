"""Render frozen modelling stages from typed inputs and prior artifacts."""

from __future__ import annotations

import json

from gta.completion import Message
from pydantic import BaseModel

from .engine import format_annotation_example
from .modelling_inputs import ModellingInput, PreparedModellingRun, StageProposal
from .pipelines import resolve_installed_pipeline
from .prompts import PREPARED_CQS, PromptSet, PromptStage, prepare_prompt, render_messages
from .stages.artifacts import ABoxProposal, ModelCompletionProposal, SHACLProposal, TBoxProposal
from .stages.assessments import AssessmentProposal
from .stages.modelling import CQProposal, ModelProposal, PlanProposal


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


def render_modelling_stage_messages(
    prompt_set: PromptSet, stage: PromptStage, inputs: ModellingInput,
    values: dict[str, str], *, source_id: str | None = None,
    artifacts: dict[str, StageProposal | list[dict[str, object]]] | None = None,
) -> tuple[Message, ...]:
    """Render one executable stage from its exact frozen inputs and prior outputs."""
    if stage.parser == "verify_abox":
        return ()
    selected = dict(values)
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
    examples = (
        tuple(format_annotation_example(index, example) for index, example in enumerate(inputs.examples, 1))
        if stage.parser == "annotation" and inputs.example_task == "annotation"
        else ()
    )
    rendered = render_messages(prompt_set, stage.id, selected, examples=examples)
    return tuple(Message(role=role, content=content) for role, content in rendered)


def _initial_artifacts(
    inputs: ModellingInput,
) -> dict[str, StageProposal | list[dict[str, object]]]:
    """Seed the selected saved questions for preview and execution alike."""
    artifacts: dict[str, StageProposal | list[dict[str, object]]] = {}
    if inputs.selected_cqs is not None:
        artifacts[PREPARED_CQS] = inputs.selected_cqs.proposal
    return artifacts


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
