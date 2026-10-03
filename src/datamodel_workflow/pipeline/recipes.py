"""Resolve ordered recipes through the step registry, without workflow dispatch."""

from __future__ import annotations

from collections.abc import Mapping
import json
from importlib import resources

import yaml
from pydantic import ValidationError

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.request_tools import validate_recipe_tools
from datamodel_workflow.knowledge.examples import EXAMPLE_TYPES
from datamodel_workflow.generation.prompts import (
    MAX_PROMPT_BYTES,
    PromptSource,
    placeholders,
    replace_markers,
)

from .catalogue import BUILTIN_RECIPES
from .models import Recipe, RecipeStep
from datamodel_workflow.steps.registry import StepRegistry, StepSpec


def bundled_recipe(name: str, source: PromptSource) -> Recipe:
    """Load an installed authored recipe; its terminal steps are explicit YAML."""
    try:
        name = BUILTIN_RECIPES[name]
    except KeyError as error:
        raise InvalidRequest(
            "Unknown bundled recipe", code="recipe.bundle_unknown"
        ) from error
    content = (
        resources.files("datamodel_workflow.generation")
        .joinpath(f"prompt_sets/{name}_recipe.yaml")
        .read_text(encoding="utf-8")
    )
    return load_recipe(content, source)


def load_recipe(
    content: str,
    source: PromptSource,
) -> Recipe:
    """Read authored steps or installed prompt stages at an exact Git revision."""
    if len(content.encode("utf-8")) > MAX_PROMPT_BYTES:
        raise InvalidRequest("Recipe exceeds 128 KiB", code="recipe.size_limit")
    try:
        payload = yaml.safe_load(content)
        if not isinstance(payload, dict):
            raise InvalidRequest("Recipe must be a mapping", code="recipe.invalid_yaml")
        selected = {
            name: payload[name]
            for name in (
                "id",
                "steps",
                "blocks",
                "block_sources",
                "external_inputs",
                "automation",
                "materials",
                "applicability",
            )
            if name in payload
        }
        if set(payload) - set(selected) - {"schema_version"}:
            raise InvalidRequest("Unknown recipe fields", code="recipe.invalid_yaml")
        return Recipe.model_validate_json(
            json.dumps(
                {
                    **selected,
                    "source": source.model_dump(mode="json"),
                }
            )
        )
    except (yaml.YAMLError, ValidationError, TypeError) as error:
        raise InvalidRequest(
            "Invalid recipe YAML", code="recipe.invalid_yaml"
        ) from error


def _expand(step: RecipeStep, blocks: Mapping[str, str]) -> RecipeStep:
    def expand(source: str, count: int | None, original: str) -> str:
        if not source.startswith("block."):
            return original
        name = source[6:]
        if count is not None or name not in blocks:
            raise InvalidRequest("Unknown shared block", code="recipe.block_missing")
        text = blocks[name]
        if any(marker.startswith("block.") for marker, _ in placeholders(text)):
            raise InvalidRequest("Nested shared blocks", code="recipe.block_nested")
        return text

    return step.model_copy(
        update={
            name: tuple(
                message.model_copy(
                    update={"template": replace_markers(message.template, expand)}
                )
                for message in getattr(step, name)
            )
            for name in ("messages", "feedback", "finish")
        }
    )


def _check_bindings(
    step: RecipeStep,
    spec: StepSpec,
    prior: Mapping[str, str],
    external_types: Mapping[str, str],
) -> None:
    if len(step.inputs) > 100:
        raise InvalidRequest("Too many bound inputs", code="recipe.input_limit")
    if any(spec.input_port(name) is None for name in step.inputs):
        raise InvalidRequest("Unknown input port", code="recipe.input_port_unknown")
    if any(
        port.required and name not in step.inputs for name, port in spec.inputs.items()
    ):
        raise InvalidRequest(
            "Required input missing", code="recipe.required_input_missing"
        )
    for name, producer in step.inputs.items():
        produced = (
            external_types.get(producer[9:])
            if producer.startswith("external.")
            else prior.get(producer)
        )
        if produced is None:
            raise InvalidRequest(
                "Input producer must precede consumer",
                code="recipe.input_producer_unknown",
            )
        port = spec.input_port(name)
        assert port is not None
        if produced != "*" and not port.accepts(produced):
            raise InvalidRequest(
                "Input result type mismatch", code="recipe.input_kind_mismatch"
            )
    if spec.binding_check is not None:
        spec.binding_check(step.inputs)


def _check_first_messages(step: RecipeStep) -> None:
    for message in step.messages:
        for marker, count in placeholders(message.template):
            if marker.startswith("input.") and (
                marker[6:] not in step.inputs or count is not None
            ):
                raise InvalidRequest(
                    "Unbound input marker", code="recipe.input_marker_unbound"
                )
            if marker.startswith("stage.") and (
                marker[6:] not in step.inputs.values() or count is not None
            ):
                raise InvalidRequest(
                    "Unbound producer marker", code="recipe.input_marker_unbound"
                )
            if count is not None and not _is_examples(marker):
                raise InvalidRequest(
                    "Count is only supported for examples", code="recipe.marker_count"
                )


def _is_examples(marker: str) -> bool:
    return marker == "examples" or marker.startswith("examples.")


def _check_messages(step: RecipeStep, spec: StepSpec) -> None:
    validate_recipe_tools(step.tools, spec.needs)
    if spec.mode == "ai" and not step.messages:
        raise InvalidRequest(
            "AI step requires messages", code="recipe.messages_required"
        )
    if spec.mode != "ai" and (
        step.messages or step.feedback or step.finish or step.tools
    ):
        raise InvalidRequest(
            "Non-AI step has provider instructions", code="recipe.non_ai_prompt"
        )
    _check_first_messages(step)
    _check_template_selections(step, spec)
    for message in (*step.feedback, *step.finish):
        if any(
            marker.startswith(("input.", "stage."))
            or (count is not None and not _is_examples(marker))
            for marker, count in placeholders(message.template)
        ):
            raise InvalidRequest(
                "Unsupported followup marker", code="recipe.followup_marker"
            )


def _check_template_selections(step: RecipeStep, spec: StepSpec) -> None:
    if set(step.example_slots) & set(EXAMPLE_TYPES):
        raise InvalidRequest(
            "Example slot uses a reserved name", code="recipe.example_slot_reserved"
        )
    if step.example_slots and "examples" not in spec.needs:
        raise InvalidRequest(
            "Step does not declare examples", code="recipe.example_context"
        )
    if step.ontology_parts and "ontology" not in spec.needs:
        raise InvalidRequest(
            "Step does not declare ontology", code="recipe.ontology_context"
        )
    examples, parts = _selection_markers(step)
    if examples != step.example_slots.keys() or parts != step.ontology_parts.keys():
        raise InvalidRequest(
            "Unused template selection", code="recipe.selection_unused"
        )


def _example_slot_marker(
    step: RecipeStep, marker: str, count: int | None
) -> str | None:
    if not marker.startswith("examples.") or marker[9:] in EXAMPLE_TYPES:
        return None
    alias = marker[9:]
    rule = step.example_slots.get(alias)
    if rule is None:
        raise InvalidRequest("Unknown example slot", code="recipe.example_slot_unknown")
    if count is not None:
        raise InvalidRequest(
            "Named example counts belong to the slot rule",
            code="recipe.example_slot_count",
        )
    return alias


def _selection_markers(step: RecipeStep) -> tuple[set[str], set[str]]:
    examples: set[str] = set()
    parts: set[str] = set()
    for message in (*step.messages, *step.feedback, *step.finish):
        for marker, count in placeholders(message.template):
            alias = _example_slot_marker(step, marker, count)
            if alias is not None:
                examples.add(alias)
            if marker.startswith("ontology."):
                alias = marker[9:]
                if alias not in step.ontology_parts:
                    raise InvalidRequest(
                        "Unknown ontology reference",
                        code="recipe.ontology_part_unknown",
                    )
                parts.add(alias)
    return examples, parts


def resolve_output_type(
    step: RecipeStep,
    spec: StepSpec,
    prior: Mapping[str, str],
    external_types: Mapping[str, str],
) -> str:
    if spec.output_from is None:
        return spec.output.name
    producer = step.inputs[spec.output_from]
    return (
        external_types[producer[9:]]
        if producer.startswith("external.")
        else prior[producer]
    )


def _external_types(
    recipe: Recipe, input_types: Mapping[str, str] | None
) -> dict[str, str]:
    external_types = dict(recipe.external_inputs)
    for alias, actual in (input_types or {}).items():
        alias = alias.removeprefix("external.")
        declared = external_types.get(alias)
        if declared is None or (declared != "*" and declared != actual):
            raise InvalidRequest(
                "External input type differs from recipe",
                code="recipe.input_kind_mismatch",
            )
        external_types[alias] = actual
    return external_types


def _blocks(recipe: Recipe) -> dict[str, str]:
    blocks = dict(recipe.blocks)
    for block in recipe.block_sources:
        if block.block_id in blocks and blocks[block.block_id] != block.text:
            raise InvalidRequest(
                "Conflicting pinned block", code="recipe.block_conflict"
            )
        blocks[block.block_id] = block.text
    return blocks


def resolve(
    recipe: Recipe,
    registry: StepRegistry,
    input_types: Mapping[str, str] | None = None,
) -> tuple[RecipeStep, ...]:
    """Check each binding against its declared port before any provider call."""
    external_types = _external_types(recipe, input_types)
    blocks = _blocks(recipe)
    prior: dict[str, str] = {}
    consumed: set[str] = set()
    resolved: list[RecipeStep] = []
    for authored in recipe.steps:
        step = _expand(authored, blocks)
        spec = registry.get(step.kind)
        if step.id in prior:
            raise InvalidRequest("Duplicate step ID", code="recipe.duplicate_step")
        _check_bindings(step, spec, prior, external_types)
        consumed.update(
            producer for producer in step.inputs.values() if producer in prior
        )
        _check_messages(step, spec)
        prior[step.id] = resolve_output_type(step, spec, prior, external_types)
        resolved.append(step)
    if any(
        step.id not in consumed and not registry.get(step.kind).terminal
        for step in resolved[:-1]
    ):
        raise InvalidRequest("Step result is unused", code="recipe.stage_not_consumed")
    if (
        sum(
            len(message.template.encode("utf-8"))
            for step in resolved
            for message in (*step.messages, *step.feedback, *step.finish)
        )
        > MAX_PROMPT_BYTES
    ):
        raise InvalidRequest(
            "Expanded recipe exceeds 128 KiB", code="recipe.size_limit"
        )
    return tuple(resolved)
