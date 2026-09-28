"""Assemble editable recipes from the installed, pinned prompt sources."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..content_hash import utf8_sha256
from .pipelines import input_port_for_output, resolve_installed_pipeline, stage_output_kind
from .prompts import (
    PromptBasedOn, PromptBasedOnComponent, PromptMessage, PromptSet, PromptSource,
    PromptStage, bundled_cq_prompt, parse_prompt_set,
)

_LEGACY_OUTPUT = re.compile(r"\{stage\.([a-z][a-z0-9_-]*)\.output\}")


@dataclass(frozen=True)
class Starter:
    id: str
    display_name: str
    description: str
    prompt_set: PromptSet
    components: tuple[PromptBasedOnComponent, ...]


def _typed_stages(prompt_set: PromptSet) -> tuple[PromptStage, ...]:
    """Translate old output references once, using the installed type contracts."""
    if prompt_set.schema_version == 2:
        return prompt_set.stages
    seen: dict[str, PromptStage] = {}
    converted: list[PromptStage] = []
    for stage in prompt_set.stages:
        inputs: dict[str, str] = {}

        def bind(match: re.Match[str]) -> str:
            producer_id = match.group(1)
            producer = seen.get(producer_id)
            if producer is None or producer_id not in stage.depends_on:
                raise ValueError(f"stage {stage.id} has an unbound legacy output")
            port = input_port_for_output(stage, stage_output_kind(producer))
            if port in inputs and inputs[port] != producer_id:
                raise ValueError(f"stage {stage.id} has ambiguous {port} producers")
            inputs[port] = producer_id
            return f"{{input.{port}}}"

        messages = tuple(PromptMessage(
            role=message.role, template=_LEGACY_OUTPUT.sub(bind, message.template),
        ) for message in stage.messages)
        if set(stage.depends_on) != set(inputs.values()):
            raise ValueError(f"stage {stage.id} has a dependency without an output binding")
        converted.append(stage.model_copy(update={
            "depends_on": (), "inputs": inputs, "messages": messages,
        }))
        seen[stage.id] = stage
    return tuple(converted)


def _starter(
    *, starter_id: str, display_name: str, description: str,
    stages: tuple[PromptStage, ...], components: tuple[PromptBasedOnComponent, ...],
) -> Starter:
    prompt_set = PromptSet.model_validate({
        "schema_version": 2, "id": starter_id,
        "stages": [stage.model_dump(mode="json") for stage in stages],
        "based_on": PromptBasedOn(display_name=display_name, components=components).model_dump(mode="json"),
    })
    resolve_installed_pipeline(prompt_set, "datamodel")
    return Starter(starter_id, display_name, description, prompt_set, components)


def build_starters(
    modelling_source: PromptSource, modelling_content: str,
    annotation: tuple[PromptSource, str] | None = None,
) -> tuple[Starter, ...]:
    """Reuse installed prompt text and tools; only the typed handoff is added."""
    modelling = parse_prompt_set(modelling_content)
    resolve_installed_pipeline(modelling, "datamodel")
    cq_prompt = parse_prompt_set(bundled_cq_prompt())
    resolve_installed_pipeline(cq_prompt, "datamodel")
    cqs = Starter(
        id="cq_only_v1", display_name="Propose questions",
        description="Propose independent competency questions from saved intent and source material for review and revision.",
        prompt_set=cq_prompt.model_copy(update={"id": "cq_only_v1"}), components=(),
    )
    modelling_component = PromptBasedOnComponent(
        role="modelling", source=modelling_source,
        prompt_sha256=utf8_sha256(modelling_content),
    )
    modern = _starter(
        starter_id="rg_cq_shacl_v1", display_name="CQ & SHACL",
        description="Develop proposed questions, ontology changes, SHACL requirements and queries for human review.",
        stages=_typed_stages(modelling), components=(modelling_component,),
    )
    if annotation is None:
        return (modern, cqs)
    annotation_source, annotation_content = annotation
    ner = parse_prompt_set(annotation_content)
    resolve_installed_pipeline(ner, "annotation")
    annotation_stage = _typed_stages(ner)[0]
    modelling_stages = list(_typed_stages(modelling))
    if any(stage.parser == "annotation" for stage in modelling_stages):
        raise ValueError("modelling prompt already includes an annotation stage")
    used_ids = {stage.id for stage in modelling_stages}
    if annotation_stage.id in used_ids:
        candidate = "ner_annotate"
        suffix = 2
        while candidate in used_ids:
            candidate = f"ner_annotate_{suffix}"
            suffix += 1
        annotation_stage = annotation_stage.model_copy(update={"id": candidate})
    first_plan = next((index for index, stage in enumerate(modelling_stages)
                       if stage.parser == "plan"), None)
    if first_plan is None:
        raise ValueError("modelling prompt has no plan stage")
    plan = modelling_stages[first_plan]
    if "annotations" in plan.inputs:
        raise ValueError("modelling plan already binds annotations")
    messages = (*plan.messages, PromptMessage(
        role="user", template="Selected source annotations:\n{input.annotations}",
    ))
    modelling_stages[first_plan] = plan.model_copy(update={
        "inputs": {**plan.inputs, "annotations": annotation_stage.id},
        "messages": messages,
    })
    ner_component = PromptBasedOnComponent(
        role="annotation", source=annotation_source,
        prompt_sha256=utf8_sha256(annotation_content),
    )
    composed = _starter(
        starter_id="rg_ner_opa_v1", display_name="NER & OPA",
        description="Adapt the installed NER and ontology prompts into annotation, JSON planning and model proposal stages with checks and human review.",
        stages=(annotation_stage, *modelling_stages),
        components=(ner_component, modelling_component),
    )
    return (composed, modern, cqs)
