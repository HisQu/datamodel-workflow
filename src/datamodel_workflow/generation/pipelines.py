"""Validate ordered prompt stages and their typed output bindings before execution."""

from __future__ import annotations

from typing import Literal

from ..corpus.config import CorpusSearchPolicy
from .prompts import (
    PREPARED_INPUTS, SAVED_ARTIFACT_KINDS, PromptMessage, PromptSet, PromptStage, bundled_artifact_stages_prompt,
    bundled_cq_prompt, expanded_stage_messages, parse_prompt_set, prepared_input_kind,
    prepared_input_options, stage_placeholders,
)


# These are the data contracts between installed stage implementations. Text,
# examples and ontology context remain frozen request inputs, not graph nodes.
_OUTPUT_KIND = {
    "annotation": "annotations", "plan": "plan", "model": "model", "cq": "cqs",
    "tbox": "tbox", "abox": "abox", "shacl": "shacl",
    "verify_abox": "verification", "ai_review": "assessment",
}
_INPUT_KINDS = {
    "annotation": {},
    "cq": {"cqs": "cqs", "prior_model": "model"},
    "plan": {"annotations": "annotations", "cqs": "cqs", "prior_model": "model"},
    "tbox": {"plan": "plan", "prior_model": "model"},
    "abox": {"plan": "plan", "tbox": "tbox", "prior_model": "model"},
    "shacl": {"plan": "plan", "tbox": "tbox", "abox": "abox", "prior_model": "model"},
    "model": {"plan": "plan", "tbox": "tbox", "abox": "abox", "shacl": "shacl",
              "prior_model": "model", "verification": "verification",
              "assessment": "assessment"},
    "verify_abox": {"tbox": "tbox", "abox": "abox", "shacl": "shacl"},
    "ai_review": {"annotations": "annotations", "cqs": "cqs", "plan": "plan",
                  "tbox": "tbox", "abox": "abox", "shacl": "shacl",
                  "model": "model", "verification": "verification"},
}
_REQUIRED_INPUTS = {"annotation": (), "cq": (), "plan": (), "tbox": (),
                    "abox": (), "shacl": (), "model": ("plan",),
                    "verify_abox": ("tbox", "abox", "shacl"), "ai_review": ()}
_ASSESSMENT_TARGET_PORTS = frozenset({
    "annotations", "cqs", "plan", "tbox", "abox", "shacl", "model",
})


def stage_output_kind(stage: PromptStage) -> str:
    """Return the semantic type emitted by an installed composable stage."""
    try:
        return _OUTPUT_KIND[stage.parser]
    except KeyError as error:
        raise ValueError(f"stage {stage.id} has no composable output contract") from error


def input_port_for_output(consumer: PromptStage, output_kind: str) -> str:
    """Find the unique typed input slot accepting a producer's output."""
    ports = _INPUT_KINDS.get(consumer.parser, {})
    matches = [name for name, accepted in ports.items() if accepted == output_kind]
    if len(matches) != 1:
        raise ValueError(f"stage {consumer.id} cannot consume {output_kind}")
    return matches[0]


def stage_type_catalogue(
    *, search_policy: CorpusSearchPolicy | None = None,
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

    return [
        {
            "type": kind,
            "output": output,
            "execution_mode": "deterministic" if kind == "verify_abox" else "provider",
            "tools": list(available_tool_names(search_policy=search_policy))
            if kind not in {"annotation", "verify_abox"} else [],
            **({"starter_messages": [message.model_dump(mode="json")
                                    for message in starter_messages[kind]]}
               if kind in starter_messages else {}),
            "inputs": [
                {"name": name, "accepts": accepted, "required": name in _REQUIRED_INPUTS[kind],
                 **({"saved_artifact": True} if accepted in SAVED_ARTIFACT_KINDS else {}),
                 **({"external_sources": options}
                    if (options := prepared_input_options(kind, name)) else {})}
                for name, accepted in _INPUT_KINDS[kind].items()
            ],
        }
        for kind, output in _OUTPUT_KIND.items()
    ]


def terminal_model_stage_ids(prompt_yaml: str) -> tuple[str, str]:
    """Select the exact plan and terminal model named by a frozen recipe."""
    prompt_set = parse_prompt_set(prompt_yaml)
    stages = resolve_installed_pipeline(prompt_set, "datamodel")
    model = stages[-1]
    if model.parser != "model":
        raise ValueError("frozen recipe does not end with a model proposal")
    if prompt_set.schema_version == 2:
        return model.inputs["plan"], model.id
    plan = next(stage for stage in stages if stage.parser == "plan")
    return plan.id, model.id


def terminal_cq_stage_id(prompt_yaml: str) -> str:
    """Select the exact CQ output of a frozen independent question recipe."""
    return terminal_artifact_stage_id(prompt_yaml, "cq")


def terminal_artifact_stage_id(
    prompt_yaml: str, kind: Literal["cq", "tbox", "abox", "shacl", "verify_abox", "ai_review"],
) -> str:
    """Select one independent artifact through the frozen terminal binding."""
    stages = resolve_installed_pipeline(parse_prompt_set(prompt_yaml), "datamodel")
    if stages[-1].parser != kind:
        raise ValueError(f"frozen recipe does not end with a {kind} proposal")
    return stages[-1].id


def _resolve_composed(prompt_set: PromptSet, task: str) -> tuple[PromptStage, ...]:
    if task != "datamodel":
        raise ValueError("typed composition currently produces a reviewed datamodel proposal")
    from .request_tools import validate_tool_names

    if prompt_set.stages[-1].parser not in {"model", "cq", "tbox", "abox", "shacl", "verify_abox", "ai_review"}:
        raise ValueError("datamodel composition must end with an installed proposal")
    prior: dict[str, str] = {}
    resolved: list[PromptStage] = []
    for stage in prompt_set.stages:
        kind = stage.parser
        output = stage_output_kind(stage)
        allowed = _INPUT_KINDS[kind]
        unknown = set(stage.inputs) - set(allowed)
        if unknown:
            raise ValueError(f"stage {stage.id} has unknown input port: {sorted(unknown)[0]}")
        missing = set(_REQUIRED_INPUTS[kind]) - set(stage.inputs)
        if missing:
            raise ValueError(f"stage {stage.id} lacks required input: {sorted(missing)[0]}")
        if kind == "model":
            parts = {"tbox", "abox", "shacl"} & set(stage.inputs)
            if parts and parts != {"tbox", "abox", "shacl"}:
                raise ValueError(f"stage {stage.id} must bind tbox, abox and shacl together")
        if kind == "ai_review" and len(_ASSESSMENT_TARGET_PORTS & set(stage.inputs)) != 1:
            raise ValueError(f"stage {stage.id} must bind exactly one assessment target")
        for port, producer in stage.inputs.items():
            actual = prepared_input_kind(kind, port, producer) or prior.get(producer)
            if producer.startswith("external."):
                actual = prompt_set.external_inputs.get(producer[9:])
            if actual is None:
                raise ValueError(f"stage {stage.id} input {port} refers to a later or unknown stage")
            if actual != allowed[port]:
                raise ValueError(
                    f"stage {stage.id} input {port} needs {allowed[port]}, got {actual}"
                )
        if kind == "ai_review" and "verification" in stage.inputs:
            _require_matching_verification(stage, resolved)
        validate_tool_names(tuple(stage.tools))
        markers = _markers(prompt_set, stage)
        if kind == "verify_abox":
            if stage.tools or stage.messages:
                raise ValueError("deterministic ABox verification has no messages or tools")
        elif kind == "annotation":
            if stage.tools:
                raise ValueError("annotation stage cannot use request tools")
            _require_annotation_sources(prompt_set, stage)
        elif not {"intent", "sources", "guidelines", "datamodel.relevant",
                  "interpretation_policy", "proposal_schema"} <= markers:
            raise ValueError(
                f"{kind} prompts must include intent, sources, model, guidelines, policy and output schema"
            )
        prior[stage.id] = output
        resolved.append(stage.model_copy(update={"depends_on": tuple(dict.fromkeys(
            producer for producer in stage.inputs.values()
            if producer not in PREPARED_INPUTS and not producer.startswith("external.")
        ))}))
    _require_terminal_ancestry(resolved)
    return tuple(resolved)


def _require_matching_verification(
    stage: PromptStage, prior_stages: list[PromptStage],
) -> None:
    """An assessment report must check the very artifact selected for assessment."""
    by_id = {item.id: item for item in prior_stages}
    target_port = next(iter(_ASSESSMENT_TARGET_PORTS & set(stage.inputs)))
    if target_port not in {"tbox", "abox", "shacl", "model"}:
        raise ValueError(f"stage {stage.id} verification cannot check {target_port}")
    verifier = by_id.get(stage.inputs["verification"])
    if verifier is None:
        # A saved report's exact references are checked against the frozen values
        # during evaluation, when those values are available.
        if "model" in stage.inputs:
            raise ValueError(f"stage {stage.id} cannot pair a saved verification with a model target")
        return
    if target_port == "model":
        target = by_id.get(stage.inputs["model"])
        if target is None:
            raise ValueError(f"stage {stage.id} cannot pair a saved model with verification")
        if any(target.inputs.get(port) != verifier.inputs[port]
               for port in ("tbox", "abox", "shacl")):
            raise ValueError(f"stage {stage.id} verification differs from its bound model parts")
        return
    if stage.inputs[target_port] != verifier.inputs[target_port]:
        raise ValueError(f"stage {stage.id} verification differs from its bound {target_port}")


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
        raise ValueError(
            f"stage {orphan} is not consumed by terminal stage {stages[-1].id}; "
            "connect it or select it as the final output"
        )


def _markers(prompt_set: PromptSet, stage: PromptStage) -> set[str]:
    return {source for source, _ in stage_placeholders(prompt_set, stage.id)}


def _require_annotation_sources(prompt_set: PromptSet, stage: PromptStage) -> None:
    if not {"intent", "allowed_labels", "guidelines", "document.header",
            "document.subentries"} <= _markers(prompt_set, stage):
        raise ValueError("annotation prompt lacks source sections or allowed labels")


def resolve_installed_pipeline(
    prompt_set: PromptSet, task: Literal["annotation", "datamodel", "extraction"],
) -> tuple[PromptStage, ...]:
    """Validate executable bindings and return the prompt's original stage order."""
    if prompt_set.schema_version == 2:
        if task == "annotation":
            stages = prompt_set.stages
            if (len(stages) != 1 or stages[0].id != "annotate"
                    or stages[0].parser != "annotation" or stages[0].tools
                    or stages[0].inputs or stages[0].depends_on):
                raise ValueError(
                    "annotation engine supports one annotate stage without tools or dependencies"
                )
            _require_annotation_sources(prompt_set, stages[0])
            return stages
        return _resolve_composed(prompt_set, task)
    stages = prompt_set.stages
    if task == "extraction":
        if (
            len(stages) != 1 or stages[0].id != "extract"
            or stages[0].parser != "extract" or stages[0].tools
            or stages[0].depends_on
        ):
            raise ValueError("extraction needs one extract stage without tools or dependencies")
        if not {"intent", "sources", "datamodel.relevant", "frozen_constraints",
                "proposal_schema"} <= _markers(prompt_set, stages[0]):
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
        _require_annotation_sources(prompt_set, stages[0])
        return stages

    if task != "datamodel":
        raise ValueError("unsupported installed pipeline task")
    from .request_tools import validate_tool_names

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
        if f"stage.{annotation.id}.output" not in _markers(prompt_set, first):
            raise ValueError("plan stage must consume configured source annotations")
    for stage in models:
        if stage.parser != "model" or first.id not in stage.depends_on:
            raise ValueError("every model stage must depend on the proposed plan")
        if f"stage.{first.id}.output" not in _markers(prompt_set, stage):
            raise ValueError("model stages must consume their proposed questions")
    for stage in stages:
        validate_tool_names(tuple(stage.tools))
        markers = _markers(prompt_set, stage)
        if stage.parser == "annotation":
            _require_annotation_sources(prompt_set, stage)
        elif not {"intent", "sources", "guidelines", "datamodel.relevant",
                  "interpretation_policy", "proposal_schema"} <= markers:
            raise ValueError(
                "modelling prompts must include intent, sources, model, guidelines, policy and output schema"
            )
    return stages
