"""Validate ordered prompt stages and their typed output bindings before execution."""

from __future__ import annotations

from datamodel_workflow.core.errors import InvalidRequest

from collections.abc import Mapping
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from .modelling_inputs import ResolvedModellingWorkflow

from ..corpus.config import CorpusSearchPolicy
from datamodel_workflow.generation.prompts import (
    PREPARED_INPUTS,
    PromptDefinition,
    PromptMessage,
    PromptSet,
    PromptStage,
    bundled_artifact_stages_prompt,
    bundled_cq_prompt,
    bundled_annotation_prompt,
    bundled_modelling_prompt,
    expanded_stage_messages,
    parse_prompt_set,
    prepared_input_kind,
    prepared_input_options,
    stage_placeholders,
)
from datamodel_workflow.core.result_kinds import SAVED_ARTIFACT_KINDS


# These are the data contracts between installed stage implementations. Text,
# examples and ontology context remain frozen request inputs, not graph nodes.
_OUTPUT_KIND = {
    "annotation": "annotations",
    "plan": "plan",
    "model": "model",
    "cq": "cqs",
    "tbox": "tbox",
    "abox": "abox",
    "shacl": "shacl",
    "verify_abox": "verification",
    "ai_review": "assessment",
}
_INPUT_KINDS = {
    "annotation": {},
    "cq": {"cqs": "cqs", "prior_model": "model"},
    "plan": {"annotations": "annotations", "cqs": "cqs", "prior_model": "model"},
    "tbox": {"plan": "plan", "prior_model": "model"},
    "abox": {"plan": "plan", "tbox": "tbox", "prior_model": "model"},
    "shacl": {"plan": "plan", "tbox": "tbox", "abox": "abox", "prior_model": "model"},
    "model": {
        "plan": "plan",
        "tbox": "tbox",
        "abox": "abox",
        "shacl": "shacl",
        "prior_model": "model",
        "verification": "verification",
        "assessment": "assessment",
    },
    "verify_abox": {"tbox": "tbox", "abox": "abox", "shacl": "shacl"},
    "ai_review": {
        "annotations": "annotations",
        "cqs": "cqs",
        "plan": "plan",
        "tbox": "tbox",
        "abox": "abox",
        "shacl": "shacl",
        "model": "model",
        "verification": "verification",
    },
}
_REQUIRED_INPUTS = {
    "annotation": (),
    "cq": (),
    "plan": (),
    "tbox": (),
    "abox": (),
    "shacl": (),
    "model": ("plan",),
    "verify_abox": ("tbox", "abox", "shacl"),
    "ai_review": (),
}
_ASSESSMENT_TARGET_PORTS = frozenset(
    {
        "annotations",
        "cqs",
        "plan",
        "tbox",
        "abox",
        "shacl",
        "model",
    }
)

IndependentArtifactKind = Literal[
    "plan", "tbox", "abox", "shacl", "verification", "assessment"
]
IndependentArtifactParser = Literal[
    "plan", "tbox", "abox", "shacl", "verify_abox", "ai_review"
]
INDEPENDENT_ARTIFACT_PARSERS: dict[
    IndependentArtifactKind, IndependentArtifactParser
] = {
    "plan": "plan",
    "tbox": "tbox",
    "abox": "abox",
    "shacl": "shacl",
    "verification": "verify_abox",
    "assessment": "ai_review",
}


def stage_output_kind(stage: PromptStage) -> str:
    """Return the semantic type emitted by an installed composable stage."""
    try:
        return _OUTPUT_KIND[stage.parser]
    except KeyError as error:
        raise InvalidRequest(
            f"stage {stage.id} has no composable output contract",
            code="recipe.output_contract_unsupported",
        ) from error


def input_port_for_output(consumer: PromptStage, output_kind: str) -> str:
    """Find the unique typed input slot accepting a producer's output."""
    ports = _INPUT_KINDS.get(consumer.parser, {})
    matches = [name for name, accepted in ports.items() if accepted == output_kind]
    if len(matches) != 1:
        raise InvalidRequest(
            f"stage {consumer.id} cannot consume {output_kind}",
            code="recipe.consumer_port_ambiguous",
        )
    return matches[0]


def stage_type_catalogue(
    *,
    search_policy: CorpusSearchPolicy | None = None,
) -> list[dict[str, object]]:
    """Expose the same allowed ports and producer types used by validation."""
    from .request_tools import available_tool_names

    cq_messages = parse_prompt_set(bundled_cq_prompt()).stages[0].messages
    artifact_prompt = parse_prompt_set(bundled_artifact_stages_prompt())
    artifact_messages: dict[str, tuple[PromptMessage, ...]] = {
        stage.parser: expanded_stage_messages(artifact_prompt, stage.id)
        for stage in artifact_prompt.stages
    }
    starter_messages = {"cq": cq_messages, **artifact_messages}
    followup_stages = {
        stage.parser: stage
        for content in (
            bundled_annotation_prompt(),
            bundled_modelling_prompt(),
            bundled_cq_prompt(),
            bundled_artifact_stages_prompt(),
        )
        for stage in parse_prompt_set(content).stages
    }

    return [
        {
            "type": kind,
            "output": output,
            "execution_mode": "deterministic" if kind == "verify_abox" else "provider",
            **(
                {
                    "starter_feedback": [
                        message.model_dump(mode="json")
                        for message in followup_stages[kind].feedback
                    ],
                    "starter_finish": [
                        message.model_dump(mode="json")
                        for message in followup_stages[kind].finish
                    ],
                }
                if kind in followup_stages
                else {}
            ),
            "tools": list(available_tool_names(search_policy=search_policy))
            if kind not in {"annotation", "verify_abox"}
            else [],
            **(
                {
                    "starter_messages": [
                        message.model_dump(mode="json")
                        for message in starter_messages[kind]
                    ]
                }
                if kind in starter_messages
                else {}
            ),
            "inputs": [
                {
                    "name": name,
                    "accepts": accepted,
                    "required": name in _REQUIRED_INPUTS[kind],
                    **(
                        {"saved_artifact": True}
                        if accepted in SAVED_ARTIFACT_KINDS
                        else {}
                    ),
                    **(
                        {"external_sources": options}
                        if (options := prepared_input_options(kind, name))
                        else {}
                    ),
                }
                for name, accepted in _INPUT_KINDS[kind].items()
            ],
        }
        for kind, output in _OUTPUT_KIND.items()
    ]


def _terminal_recipe(
    recipe: str | ResolvedModellingWorkflow,
) -> tuple[PromptDefinition, tuple[PromptStage, ...]]:
    if isinstance(recipe, str):
        prompt = parse_prompt_set(recipe)
        return prompt, resolve_installed_pipeline(prompt, "datamodel")
    return recipe.prompt_set, recipe.stages


def terminal_model_stage_ids(
    prompt_yaml: str | ResolvedModellingWorkflow,
) -> tuple[str, str]:
    """Select the exact plan and terminal model named by a frozen recipe."""
    _, stages = _terminal_recipe(prompt_yaml)
    model = stages[-1]
    if model.parser != "model":
        raise InvalidRequest(
            "frozen recipe does not end with a model proposal",
            code="recipe.terminal_model_required",
        )
    return model.inputs["plan"], model.id


def terminal_cq_stage_id(prompt_yaml: str | ResolvedModellingWorkflow) -> str:
    """Select the exact CQ output of a frozen independent question recipe."""
    return terminal_artifact_stage_id(prompt_yaml, "cq")


def terminal_artifact_stage_id(
    prompt_yaml: str | ResolvedModellingWorkflow,
    kind: Literal["cq", "plan", "tbox", "abox", "shacl", "verify_abox", "ai_review"],
) -> str:
    """Select one independent artifact through the frozen terminal binding."""
    _, stages = _terminal_recipe(prompt_yaml)
    if stages[-1].parser != kind:
        raise InvalidRequest(
            f"frozen recipe does not end with a {kind} proposal",
            code="recipe.terminal_artifact_kind_mismatch",
        )
    return stages[-1].id


def _require_stage_inputs(
    stage: PromptStage,
    prior: Mapping[str, str],
    external_inputs: Mapping[str, str],
) -> None:
    """Validate port types against available producers in the existing stage order."""
    kind = stage.parser
    allowed = _INPUT_KINDS[kind]
    unknown = set(stage.inputs) - set(allowed)
    if unknown:
        raise InvalidRequest(
            f"stage {stage.id} has unknown input port: {sorted(unknown)[0]}",
            code="recipe.input_port_unknown",
        )
    missing = set(_REQUIRED_INPUTS[kind]) - set(stage.inputs)
    if missing:
        raise InvalidRequest(
            f"stage {stage.id} lacks required input: {sorted(missing)[0]}",
            code="recipe.required_input_missing",
        )
    parts = {"tbox", "abox", "shacl"} & set(stage.inputs)
    if kind == "model" and parts and parts != {"tbox", "abox", "shacl"}:
        raise InvalidRequest(
            f"stage {stage.id} must bind tbox, abox and shacl together",
            code="recipe.model_parts_incomplete",
        )
    if kind == "ai_review" and len(_ASSESSMENT_TARGET_PORTS & set(stage.inputs)) != 1:
        raise InvalidRequest(
            f"stage {stage.id} must bind exactly one assessment target",
            code="recipe.assessment_target_count_invalid",
        )
    for port, producer in stage.inputs.items():
        actual = prepared_input_kind(kind, port, producer) or prior.get(producer)
        if producer.startswith("external."):
            actual = external_inputs.get(producer[9:])
        if actual is None:
            raise InvalidRequest(
                f"stage {stage.id} input {port} refers to a later or unknown stage",
                code="recipe.input_producer_unknown",
            )
        if actual != allowed[port]:
            raise InvalidRequest(
                f"stage {stage.id} input {port} needs {allowed[port]}, got {actual}",
                code="recipe.input_kind_mismatch",
            )


def _require_stage_prompt(prompt_set: PromptSet, stage: PromptStage) -> None:
    """Check the installed stage's tools and required material placeholders."""
    from .request_tools import validate_tool_names

    validate_tool_names(tuple(stage.tools))
    if stage.parser == "verify_abox":
        if stage.tools or stage.messages:
            raise InvalidRequest(
                "deterministic ABox verification has no messages or tools",
                code="recipe.deterministic_stage_has_prompt",
            )
    elif stage.parser == "annotation":
        if stage.tools:
            raise InvalidRequest(
                "annotation stage cannot use request tools",
                code="recipe.annotation_tools_forbidden",
            )
        _require_annotation_sources(prompt_set, stage)
    elif not {
        "intent",
        "sources",
        "guidelines",
        "datamodel.relevant",
        "proposal_schema",
    } <= _markers(prompt_set, stage) or not (
        {"workflow_context", "interpretation_policy"} & _markers(prompt_set, stage)
    ):
        raise InvalidRequest(
            f"{stage.parser} prompts must include intent, sources, model, guidelines, policy and output schema",
            code="recipe.proposal_markers_missing",
        )


def _resolve_composed(prompt_set: PromptSet, task: str) -> tuple[PromptStage, ...]:
    if task != "datamodel":
        raise InvalidRequest(
            "typed composition currently produces a reviewed datamodel proposal",
            code="recipe.composition_task_unsupported",
        )
    if prompt_set.stages[-1].parser not in {
        "model",
        "cq",
        *INDEPENDENT_ARTIFACT_PARSERS.values(),
    }:
        raise InvalidRequest(
            "datamodel composition must end with an installed proposal",
            code="recipe.terminal_proposal_required",
        )
    prior: dict[str, str] = {}
    resolved: list[PromptStage] = []
    for stage in prompt_set.stages:
        _require_stage_inputs(stage, prior, prompt_set.external_inputs)
        kind = stage.parser
        if kind == "ai_review" and "verification" in stage.inputs:
            _require_matching_verification(stage, resolved)
        _require_stage_prompt(prompt_set, stage)
        prior[stage.id] = stage_output_kind(stage)
        resolved.append(
            stage.model_copy(
                update={
                    "depends_on": tuple(
                        dict.fromkeys(
                            producer
                            for producer in stage.inputs.values()
                            if producer not in PREPARED_INPUTS
                            and not producer.startswith("external.")
                        )
                    )
                }
            )
        )
    _require_terminal_ancestry(resolved)
    return tuple(resolved)


def _require_matching_verification(
    stage: PromptStage,
    prior_stages: list[PromptStage],
) -> None:
    """An assessment report must check the very artifact selected for assessment."""
    by_id = {item.id: item for item in prior_stages}
    target_port = next(iter(_ASSESSMENT_TARGET_PORTS & set(stage.inputs)))
    if target_port not in {"tbox", "abox", "shacl", "model"}:
        raise InvalidRequest(
            f"stage {stage.id} verification cannot check {target_port}",
            code="recipe.verification_target_unsupported",
        )
    verifier = by_id.get(stage.inputs["verification"])
    if verifier is None:
        # A saved report's exact references are checked against the frozen values
        # during evaluation, when those values are available.
        if "model" in stage.inputs:
            raise InvalidRequest(
                f"stage {stage.id} cannot pair a saved verification with a model target",
                code="recipe.saved_verification_model_pair_forbidden",
            )
        return
    if target_port == "model":
        target = by_id.get(stage.inputs["model"])
        if target is None:
            raise InvalidRequest(
                f"stage {stage.id} cannot pair a saved model with verification",
                code="recipe.saved_model_verification_pair_forbidden",
            )
        if any(
            target.inputs.get(port) != verifier.inputs[port]
            for port in ("tbox", "abox", "shacl")
        ):
            raise InvalidRequest(
                f"stage {stage.id} verification differs from its bound model parts",
                code="recipe.verification_model_parts_mismatch",
            )
        return
    if stage.inputs[target_port] != verifier.inputs[target_port]:
        raise InvalidRequest(
            f"stage {stage.id} verification differs from its bound {target_port}",
            code="recipe.verification_target_mismatch",
        )


def _require_terminal_ancestry(stages: list[PromptStage]) -> None:
    """Do not spend on stages whose outputs cannot affect the selected result."""
    by_id = {stage.id: stage for stage in stages}
    needed = {stages[-1].id}
    pending = [stages[-1].id]
    while pending:
        current = by_id[pending.pop()]
        for producer_id in current.depends_on:
            if producer_id not in needed:
                needed.add(producer_id)
                pending.append(producer_id)
    orphan = next((stage.id for stage in stages if stage.id not in needed), None)
    if orphan is not None:
        raise InvalidRequest(
            f"stage {orphan} is not consumed by terminal stage {stages[-1].id}; "
            "connect it or select it as the final output",
            code="recipe.stage_not_consumed",
        )


def _markers(prompt_set: PromptSet, stage: PromptStage) -> set[str]:
    return {source for source, _ in stage_placeholders(prompt_set, stage.id)}


def _require_annotation_sources(prompt_set: PromptSet, stage: PromptStage) -> None:
    if not {
        "intent",
        "allowed_labels",
        "guidelines",
        "document.header",
        "document.subentries",
    } <= _markers(prompt_set, stage):
        raise InvalidRequest(
            "annotation prompt lacks source sections or allowed labels",
            code="recipe.annotation_markers_missing",
        )


def resolve_installed_pipeline(
    prompt_set: PromptSet,
    task: Literal["annotation", "datamodel", "extraction"],
) -> tuple[PromptStage, ...]:
    """Validate executable bindings and return the prompt's original stage order."""
    stages = prompt_set.stages
    if task in {"annotation", "extraction"}:
        stage_id = "annotate" if task == "annotation" else "extract"
        parser = "annotation" if task == "annotation" else "extract"
        if (
            len(stages) != 1
            or stages[0].id != stage_id
            or stages[0].parser != parser
            or stages[0].tools
            or stages[0].inputs
            or stages[0].depends_on
        ):
            raise InvalidRequest(
                f"{task} needs one {stage_id} stage without tools or dependencies",
                code="recipe.single_stage_required",
            )
        if task == "annotation":
            _require_annotation_sources(prompt_set, stages[0])
        elif not {
            "intent",
            "sources",
            "datamodel.relevant",
            "frozen_constraints",
            "proposal_schema",
        } <= _markers(prompt_set, stages[0]):
            raise InvalidRequest(
                "extraction prompt lacks source, frozen contract or output schema",
                code="recipe.extraction_markers_missing",
            )
        return stages
    return _resolve_composed(prompt_set, task)
