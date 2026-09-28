"""Assemble editable recipes from the installed, pinned prompt sources."""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping

from ..content_hash import utf8_sha256
from ..text_references import DocumentRef
from .pipelines import input_port_for_output, resolve_installed_pipeline, stage_output_kind
from .prompts import (
    PromptBasedOn, PromptBasedOnComponent, PromptMessage, PromptSet, PromptSource,
    PromptStage, bundled_cq_prompt, bundled_artifact_stages_prompt,
    expanded_stage_messages, parse_prompt_set, placeholders, replace_markers,
)

NER_OPA_STARTER_ID = "rg_ner_opa_v2"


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
        return tuple(stage.model_copy(update={
            "messages": expanded_stage_messages(prompt_set, stage.id),
        }) for stage in prompt_set.stages)
    seen: dict[str, PromptStage] = {}
    converted: list[PromptStage] = []
    for stage in prompt_set.stages:
        inputs: dict[str, str] = {}

        def bind(source: str, count: int | None, original: str) -> str:
            if not source.startswith("stage."):
                return original
            if count is not None:
                raise ValueError("stage output references cannot take a count")
            parts = source.split(".")
            if len(parts) != 3 or parts[2] != "output":
                raise ValueError(f"stage {stage.id} has an invalid legacy output")
            producer_id = parts[1]
            producer = seen.get(producer_id)
            if producer is None or producer_id not in stage.depends_on:
                raise ValueError(f"stage {stage.id} has an unbound legacy output")
            port = input_port_for_output(stage, stage_output_kind(producer))
            if port in inputs and inputs[port] != producer_id:
                raise ValueError(f"stage {stage.id} has ambiguous {port} producers")
            inputs[port] = producer_id
            return f"{{input.{port}}}"

        messages = tuple(PromptMessage(
            role=message.role, template=replace_markers(message.template, bind),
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
    materials: Mapping[str, DocumentRef] | None = None,
) -> Starter:
    payload = {
        "schema_version": 2, "id": starter_id,
        "stages": [stage.model_dump(mode="json") for stage in stages],
    }
    if components:
        payload["based_on"] = PromptBasedOn(
            display_name=display_name, components=components,
        ).model_dump(mode="json")
    used_materials = {
        source.partition(".")[2]
        for stage in stages for message in stage.messages
        for source, _ in placeholders(message.template)
        if source.startswith("material.")
    }
    if used_materials:
        supplied = materials or {}
        if not used_materials <= supplied.keys():
            raise ValueError("starter material marker has no exact source reference")
        payload["materials"] = {
            alias: supplied[alias].model_dump(mode="json") for alias in sorted(used_materials)
        }
    prompt_set = PromptSet.model_validate(payload)
    resolve_installed_pipeline(prompt_set, "datamodel")
    return Starter(starter_id, display_name, description, prompt_set, components)


def _merged_materials(*prompt_sets: PromptSet) -> dict[str, DocumentRef]:
    """Retain exact aliases across installed components without silently rebinding one."""
    combined: dict[str, DocumentRef] = {}
    for prompt_set in prompt_sets:
        for alias, reference in prompt_set.materials.items():
            if alias in combined and combined[alias] != reference:
                raise ValueError(f"installed prompts disagree on material alias {alias}")
            combined[alias] = reference
    return combined


def _bind(stage: PromptStage, **inputs: str) -> PromptStage:
    """Bind a bundled stage to exact typed producer outputs in this recipe."""
    messages = (*stage.messages, *(PromptMessage(
        role="user", template=f"Bound {port} proposal:\n{{input.{port}}}",
    ) for port in inputs))
    return stage.model_copy(update={"inputs": inputs, "messages": messages})


def _starter_examples(stage: PromptStage, task: str) -> PromptStage:
    """Bind a pinned component's example slot to its own task exactly once."""
    marker = f"{{examples.{task}:1}}"
    found = False

    def bind(source: str, count: int | None, original: str) -> str:
        nonlocal found
        if source == "examples" or source.startswith("examples."):
            found = True
            return marker
        return original

    messages = tuple(message.model_copy(update={
        "template": replace_markers(message.template, bind),
    }) for message in stage.messages)
    if not found:
        index = next((index for index in range(len(messages) - 1, -1, -1)
                      if messages[index].role == "user"), None)
        if index is None:
            raise ValueError("starter example stage needs a user message")
        messages = tuple(message.model_copy(update={
            "template": message.template + "\n\nReviewed examples:\n" + marker,
        }) if position == index else message for position, message in enumerate(messages))
    return stage.model_copy(update={"messages": messages})


def _without_examples(stage: PromptStage) -> PromptStage:
    """Move model precedent out of planning and into the terminal model stage."""
    return stage.model_copy(update={"messages": tuple(message.model_copy(update={
        "template": replace_markers(
            message.template,
            lambda source, count, original: "" if source == "examples"
            or source.startswith("examples.") else original,
        ),
    }) for message in stage.messages)})


def _artifact_starters(components: tuple[PromptStage, ...]) -> tuple[Starter, ...]:
    names = {
        "tbox": ("TBox proposal", "Propose ontology vocabulary for review."),
        "abox": ("ABox proposal", "Propose source-grounded assertions and evidence for review."),
        "shacl": ("SHACL proposal", "Propose data requirements and shapes for review."),
    }
    return tuple(_starter(
        starter_id=f"{stage.id}_only_v1", display_name=names[stage.id][0],
        description=names[stage.id][1], stages=(stage,), components=(),
    ) for stage in components if stage.id in names)


def _composed_stages(
    plan: PromptStage, legacy_model: PromptStage,
    artifacts: tuple[PromptStage, ...],
) -> tuple[PromptStage, ...]:
    if plan.parser != "plan" or legacy_model.parser != "model":
        raise ValueError("installed modelling prompt must provide plan and model")
    tbox, abox, shacl, completion = artifacts[:4]
    return (
        plan,
        _bind(tbox, plan=plan.id),
        _bind(abox, plan=plan.id, tbox=tbox.id),
        _bind(shacl, plan=plan.id, tbox=tbox.id, abox=abox.id),
        _bind(completion.model_copy(update={"tools": legacy_model.tools}),
              plan=plan.id, tbox=tbox.id, abox=abox.id, shacl=shacl.id),
    )


def _verification_stages(
    composed: tuple[PromptStage, ...], artifacts: tuple[PromptStage, ...],
) -> tuple[PromptStage, ...]:
    """Reuse the same frozen source proposals before an offline verification."""
    plan, tbox, abox, shacl = composed[:4]
    verifier = artifacts[4].model_copy(update={
        "inputs": {"tbox": tbox.id, "abox": abox.id, "shacl": shacl.id},
    })
    return plan, tbox, abox, shacl, verifier


def build_starters(
    modelling_source: PromptSource, modelling_content: str,
    annotation: tuple[PromptSource, str] | None = None,
) -> tuple[Starter, ...]:
    """Offer one pinned full-model path and one bundled decomposed path."""
    modelling = parse_prompt_set(modelling_content)
    resolve_installed_pipeline(modelling, "datamodel")
    plan, legacy_model = _typed_stages(modelling)
    cq_prompt = parse_prompt_set(bundled_cq_prompt())
    resolve_installed_pipeline(cq_prompt, "datamodel")
    artifact_prompt = parse_prompt_set(bundled_artifact_stages_prompt())
    artifact_components = tuple(stage.model_copy(update={
        "messages": expanded_stage_messages(artifact_prompt, stage.id),
    }) for stage in artifact_prompt.stages)
    artifact_starters = _artifact_starters(artifact_components)
    cqs = Starter(
        id="cq_only_v1", display_name="Propose questions",
        description="Propose independent competency questions from saved intent and source material for review and revision.",
        prompt_set=cq_prompt.model_copy(update={"id": "cq_only_v1"}), components=(),
    )
    modelling_component = PromptBasedOnComponent(
        role="modelling", source=modelling_source,
        prompt_sha256=utf8_sha256(modelling_content),
    )
    composed_stages = _composed_stages(plan, legacy_model, artifact_components)
    modern = _starter(
        starter_id="rg_cq_shacl_v1", display_name="CQ & SHACL",
        description="Plan the work, then propose ontology terms, data and shapes in separate steps for review.",
        stages=composed_stages, components=(modelling_component,),
        materials=modelling.materials,
    )
    verification_stages = _verification_stages(composed_stages, artifact_components)
    verification = _starter(
        starter_id="rg_cq_shacl_verification_v1", display_name="Verify proposed data",
        description="Check the proposed TBox, ABox and SHACL against the pinned snapshot for review.",
        stages=verification_stages, components=(modelling_component,),
        materials=modelling.materials,
    )
    assessment = _starter(
        starter_id="rg_cq_shacl_assessment_v1", display_name="Assess proposed data",
        description="Check proposed data and collect cited AI findings for human review.",
        stages=(*verification_stages, _bind(
            artifact_components[5], abox=verification_stages[2].id,
            verification=verification_stages[4].id,
        )), components=(modelling_component,),
        materials=modelling.materials,
    )
    if annotation is None:
        return (modern, cqs, *artifact_starters, verification, assessment)
    annotation_source, annotation_content = annotation
    ner = parse_prompt_set(annotation_content)
    resolve_installed_pipeline(ner, "annotation")
    annotation_stage = _starter_examples(_typed_stages(ner)[0], "annotation")
    used_ids = {plan.id, legacy_model.id}
    if annotation_stage.id in used_ids:
        candidate = "ner_annotate"
        suffix = 2
        while candidate in used_ids:
            candidate = f"ner_annotate_{suffix}"
            suffix += 1
        annotation_stage = annotation_stage.model_copy(update={"id": candidate})
    if "annotations" in plan.inputs:
        raise ValueError("modelling plan already binds annotations")
    plan = _without_examples(plan)
    messages = (*plan.messages, PromptMessage(
        role="user", template="Selected source annotations:\n{input.annotations}",
    ))
    annotated_plan = plan.model_copy(update={
        "inputs": {**plan.inputs, "annotations": annotation_stage.id},
        "messages": messages,
    })
    ner_component = PromptBasedOnComponent(
        role="annotation", source=annotation_source,
        prompt_sha256=utf8_sha256(annotation_content),
    )
    composed = _starter(
        starter_id=NER_OPA_STARTER_ID, display_name="NER & OPA",
        description="Annotate source records, plan the model, and propose ontology and data together for review.",
        stages=(annotation_stage, annotated_plan,
                _starter_examples(legacy_model, "datamodel")),
        components=(ner_component, modelling_component),
        materials=_merged_materials(ner, modelling),
    )
    return (composed, modern, cqs, *artifact_starters, verification, assessment)
