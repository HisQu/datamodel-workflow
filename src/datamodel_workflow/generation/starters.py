"""Assemble editable recipes from the installed, pinned prompt sources."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation

from dataclasses import dataclass
from collections.abc import Callable, Mapping

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.text_references import DocumentRef
from .pipelines import resolve_installed_pipeline
from .prompts import (
    PromptBasedOn,
    PromptBasedOnComponent,
    PromptMessage,
    PromptSet,
    PromptSource,
    PromptStage,
    bundled_cq_prompt,
    bundled_artifact_stages_prompt,
    expanded_stage_messages,
    parse_prompt_set,
    placeholders,
    replace_markers,
    prepare_prompt,
    ResolvedPromptBlock,
    resolve_prompt_blocks,
)

NER_OPA_STARTER_ID = "rg_ner_opa_v2"


@dataclass(frozen=True)
class Starter:
    id: str
    display_name: str
    description: str
    prompt_set: PromptSet
    components: tuple[PromptBasedOnComponent, ...]


def _shared_alias(role: str, alias: str) -> str:
    name = f"{role}_{alias}"
    return name if len(name) <= 40 else f"{role}_{alias[:27]}_{utf8_sha256(alias)[:8]}"


def _typed_stages(prompt_set: PromptSet, role: str) -> tuple[PromptStage, ...]:
    """Copy inline text while retaining each shared block's immutable reference."""

    def namespace(source: str, count: int | None, original: str) -> str:
        alias = source.partition(".")[2]
        return (
            f"{{block.{_shared_alias(role, alias)}}}"
            if source.startswith("block.") and alias in prompt_set.block_sources
            else original
        )

    return tuple(
        stage.model_copy(
            update={
                kind: tuple(
                    message.model_copy(
                        update={
                            "template": replace_markers(message.template, namespace)
                        }
                    )
                    for message in expanded_stage_messages(
                        prompt_set, stage.id, kind=kind, allow_unresolved=True
                    )
                )
                for kind in ("messages", "feedback", "finish")
            }
        )
        for stage in prompt_set.stages
    )


def _starter(
    *,
    starter_id: str,
    display_name: str,
    description: str,
    stages: tuple[PromptStage, ...],
    components: tuple[PromptBasedOnComponent, ...],
    materials: Mapping[str, DocumentRef] | None = None,
    shared_blocks: Mapping[str, ResolvedPromptBlock] | None = None,
) -> Starter:
    payload = {
        "schema_version": 2,
        "id": starter_id,
        "stages": [stage.model_dump(mode="json") for stage in stages],
    }
    if components:
        payload["based_on"] = PromptBasedOn(
            display_name=display_name,
            components=components,
        ).model_dump(mode="json")
    used_materials = {
        source.partition(".")[2]
        for stage in stages
        for message in stage.messages
        for source, _ in placeholders(message.template)
        if source.startswith("material.")
    }
    if used_materials:
        supplied = materials or {}
        if not used_materials <= supplied.keys():
            raise IntegrityViolation(
                "starter material marker has no exact source reference"
            )
        payload["materials"] = {
            alias: supplied[alias].model_dump(mode="json")
            for alias in sorted(used_materials)
        }
    used_blocks = {
        source.partition(".")[2]
        for stage in stages
        for message in (*stage.messages, *stage.feedback, *stage.finish)
        for source, _ in placeholders(message.template)
        if source.startswith("block.")
    }
    frozen = {
        alias: block
        for alias, block in (shared_blocks or {}).items()
        if alias in used_blocks
    }
    if frozen:
        payload["block_sources"] = {
            alias: block.model_dump(mode="json", exclude={"text"})
            for alias, block in frozen.items()
        }
    prompt_set = PromptSet.model_validate(payload)
    effective = (
        resolve_prompt_blocks(prompt_set, components[0].source, frozen=frozen)
        if frozen
        else prompt_set
    )
    resolve_installed_pipeline(effective, "datamodel")
    return Starter(starter_id, display_name, description, prompt_set, components)


def _merged_materials(*prompt_sets: PromptSet) -> dict[str, DocumentRef]:
    """Retain exact aliases across installed components without silently rebinding one."""
    combined: dict[str, DocumentRef] = {}
    for prompt_set in prompt_sets:
        for alias, reference in prompt_set.materials.items():
            if alias in combined and combined[alias] != reference:
                raise IntegrityViolation(
                    f"installed prompts disagree on material alias {alias}"
                )
            combined[alias] = reference
    return combined


def _bind(
    stage: PromptStage, fragments: Mapping[str, str], **inputs: str
) -> PromptStage:
    """Bind a bundled stage to exact typed producer outputs in this recipe."""
    messages = (
        *stage.messages,
        *(
            PromptMessage(
                role="user",
                template=fragments[f"bound_{port}"],
            )
            for port in inputs
        ),
    )
    return stage.model_copy(update={"inputs": inputs, "messages": messages})


def _starter_examples(
    stage: PromptStage, task: str, fragments: Mapping[str, str]
) -> PromptStage:
    """Bind a pinned component's example slot to its own task exactly once."""
    marker = f"{{examples.{task}:1}}"
    found = False

    def bind(source: str, count: int | None, original: str) -> str:
        nonlocal found
        if source == "examples" or source.startswith("examples."):
            found = True
            return marker
        return original

    messages = tuple(
        message.model_copy(
            update={
                "template": replace_markers(message.template, bind),
            }
        )
        for message in stage.messages
    )
    if not found:
        index = next(
            (
                index
                for index in range(len(messages) - 1, -1, -1)
                if messages[index].role == "user"
            ),
            None,
        )
        if index is None:
            raise IntegrityViolation("starter example stage needs a user message")
        messages = tuple(
            message.model_copy(
                update={
                    "template": message.template
                    + "\n\n"
                    + fragments[f"{task}_examples"],
                }
            )
            if position == index
            else message
            for position, message in enumerate(messages)
        )
    return stage.model_copy(update={"messages": messages})


def _without_examples(stage: PromptStage) -> PromptStage:
    """Move model precedent out of planning and into the terminal model stage."""
    return stage.model_copy(
        update={
            "messages": tuple(
                message.model_copy(
                    update={
                        "template": replace_markers(
                            message.template,
                            lambda source, count, original: (
                                ""
                                if source == "examples"
                                or source.startswith("examples.")
                                else original
                            ),
                        ),
                    }
                )
                for message in stage.messages
            )
        }
    )


def _artifact_starters(components: tuple[PromptStage, ...]) -> tuple[Starter, ...]:
    names = {
        "tbox": ("TBox proposal", "Propose ontology vocabulary for review."),
        "abox": (
            "ABox proposal",
            "Propose source-grounded assertions and evidence for review.",
        ),
        "shacl": ("SHACL proposal", "Propose data requirements and shapes for review."),
    }
    return tuple(
        _starter(
            starter_id=f"{stage.id}_only_v1",
            display_name=names[stage.id][0],
            description=names[stage.id][1],
            stages=(stage,),
            components=(),
        )
        for stage in components
        if stage.id in names
    )


def _composed_stages(
    plan: PromptStage,
    legacy_model: PromptStage,
    artifacts: tuple[PromptStage, ...],
    fragments: Mapping[str, str],
) -> tuple[PromptStage, ...]:
    if plan.parser != "plan" or legacy_model.parser != "model":
        raise IntegrityViolation(
            "installed modelling prompt must provide plan and model"
        )
    tbox, abox, shacl, completion = artifacts[:4]
    return (
        plan,
        _bind(tbox, fragments, plan=plan.id),
        _bind(abox, fragments, plan=plan.id, tbox=tbox.id),
        _bind(shacl, fragments, plan=plan.id, tbox=tbox.id, abox=abox.id),
        _bind(
            completion.model_copy(update={"tools": legacy_model.tools}),
            fragments,
            plan=plan.id,
            tbox=tbox.id,
            abox=abox.id,
            shacl=shacl.id,
        ),
    )


def _verification_stages(
    composed: tuple[PromptStage, ...],
    artifacts: tuple[PromptStage, ...],
) -> tuple[PromptStage, ...]:
    """Reuse the same frozen source proposals before an offline verification."""
    plan, tbox, abox, shacl = composed[:4]
    verifier = artifacts[4].model_copy(
        update={
            "inputs": {"tbox": tbox.id, "abox": abox.id, "shacl": shacl.id},
        }
    )
    return plan, tbox, abox, shacl, verifier


def build_starters(
    modelling_source: PromptSource,
    modelling_content: str,
    annotation: tuple[PromptSource, str] | None = None,
    *,
    reader: Callable[[PromptSource], str] | None = None,
) -> tuple[Starter, ...]:
    """Offer one pinned full-model path and one bundled decomposed path."""
    modelling = prepare_prompt(modelling_content, modelling_source, reader=reader)
    resolve_installed_pipeline(modelling, "datamodel")
    plan, legacy_model = _typed_stages(parse_prompt_set(modelling_content), "mod")
    shared_blocks = {
        _shared_alias("mod", alias): block
        for alias, block in modelling.resolved_block_sources.items()
    }
    cq_prompt = parse_prompt_set(bundled_cq_prompt())
    resolve_installed_pipeline(cq_prompt, "datamodel")
    artifact_prompt = parse_prompt_set(bundled_artifact_stages_prompt())
    artifact_components = tuple(
        stage.model_copy(
            update={
                "messages": expanded_stage_messages(artifact_prompt, stage.id),
            }
        )
        for stage in artifact_prompt.stages
    )
    artifact_starters = _artifact_starters(artifact_components)
    cqs = Starter(
        id="cq_only_v1",
        display_name="Propose questions",
        description="Propose independent competency questions from saved intent and source material for review and revision.",
        prompt_set=cq_prompt.model_copy(update={"id": "cq_only_v1"}),
        components=(),
    )
    modelling_component = PromptBasedOnComponent(
        role="modelling",
        source=modelling_source,
        prompt_sha256=utf8_sha256(modelling_content),
    )
    composed_stages = _composed_stages(
        plan, legacy_model, artifact_components, artifact_prompt.blocks
    )
    modern = _starter(
        starter_id="rg_cq_shacl_v1",
        display_name="CQ & SHACL",
        description="Plan the work, then propose ontology terms, data and shapes in separate steps for review.",
        stages=composed_stages,
        components=(modelling_component,),
        materials=modelling.materials,
        shared_blocks=shared_blocks,
    )
    verification_stages = _verification_stages(composed_stages, artifact_components)
    verification = _starter(
        starter_id="rg_cq_shacl_verification_v1",
        display_name="Verify proposed data",
        description="Check the proposed TBox, ABox and SHACL against the pinned snapshot for review.",
        stages=verification_stages,
        components=(modelling_component,),
        materials=modelling.materials,
        shared_blocks=shared_blocks,
    )
    assessment = _starter(
        starter_id="rg_cq_shacl_assessment_v1",
        display_name="Assess proposed data",
        description="Check proposed data and collect cited AI findings for human review.",
        stages=(
            *verification_stages,
            _bind(
                artifact_components[5],
                artifact_prompt.blocks,
                abox=verification_stages[2].id,
                verification=verification_stages[4].id,
            ),
        ),
        components=(modelling_component,),
        materials=modelling.materials,
        shared_blocks=shared_blocks,
    )
    if annotation is None:
        return (modern, cqs, *artifact_starters, verification, assessment)
    annotation_source, annotation_content = annotation
    ner = prepare_prompt(annotation_content, annotation_source, reader=reader)
    resolve_installed_pipeline(ner, "annotation")
    annotation_stage = _starter_examples(
        _typed_stages(parse_prompt_set(annotation_content), "ner")[0],
        "annotation",
        artifact_prompt.blocks,
    )
    shared_blocks.update(
        {
            _shared_alias("ner", alias): block
            for alias, block in ner.resolved_block_sources.items()
        }
    )
    policy_position = next(
        (
            index
            for index, message in enumerate(annotation_stage.messages)
            if message.role == "user"
        ),
        0,
    )
    annotation_stage = annotation_stage.model_copy(
        update={
            "messages": (
                *annotation_stage.messages[:policy_position],
                PromptMessage(
                    role="system", template=artifact_prompt.blocks["workflow_policy"]
                ),
                *annotation_stage.messages[policy_position:],
            )
        }
    )
    used_ids = {plan.id, legacy_model.id}
    if annotation_stage.id in used_ids:
        candidate = "ner_annotate"
        suffix = 2
        while candidate in used_ids:
            candidate = f"ner_annotate_{suffix}"
            suffix += 1
        annotation_stage = annotation_stage.model_copy(update={"id": candidate})
    if "annotations" in plan.inputs:
        raise IntegrityViolation("modelling plan already binds annotations")
    plan = _without_examples(plan)
    messages = (
        *plan.messages,
        PromptMessage(
            role="user",
            template=artifact_prompt.blocks["bound_annotations"],
        ),
    )
    annotated_plan = plan.model_copy(
        update={
            "inputs": {**plan.inputs, "annotations": annotation_stage.id},
            "messages": messages,
        }
    )
    ner_component = PromptBasedOnComponent(
        role="annotation",
        source=annotation_source,
        prompt_sha256=utf8_sha256(annotation_content),
    )
    composed = _starter(
        starter_id=NER_OPA_STARTER_ID,
        display_name="NER & OPA",
        description="Annotate source records, plan the model, and propose ontology and data together for review.",
        stages=(
            annotation_stage,
            annotated_plan,
            _starter_examples(legacy_model, "datamodel", artifact_prompt.blocks),
        ),
        components=(ner_component, modelling_component),
        materials=_merged_materials(ner, modelling),
        shared_blocks=shared_blocks,
    )
    return (composed, modern, cqs, *artifact_starters, verification, assessment)
