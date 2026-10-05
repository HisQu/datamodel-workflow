"""Freeze declared context once, then render only frozen facts and typed inputs."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from pydantic import JsonValue, TypeAdapter

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.reports import Issue
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import DocumentRef, require_document_text
from datamodel_workflow.generation.context import (
    CompletionSelection,
    WorkflowContextChoice,
)
from datamodel_workflow.generation.context import Message
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.corpus.applicability import require_applicable_sources
from datamodel_workflow.knowledge.examples import (
    AcceptedExampleGroup,
)
from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.steps.kinds.context import OntologyContext
from datamodel_workflow.generation.prompts import (
    placeholders,
    replace_markers,
)
from datamodel_workflow.generation.request_tools import validate_frozen_tool_context

from datamodel_workflow.datamodel.validation.identity import report_identity
from datamodel_workflow.datamodel.validation.models import ValidationInput

from .models import (
    AutomationPolicy,
    PreparedRun,
    PreparedStep,
    ProjectConfigurationRef,
    Recipe,
    RecipeStep,
)
from datamodel_workflow.steps.models import StepResult
from .recipes import resolve
from datamodel_workflow.steps.registry import StepRegistry, StepSpec
from datamodel_workflow.steps.kinds.context import CONTEXT_SCHEMAS


@dataclass(frozen=True)
class ContextRequest:
    step: RecipeStep
    documents: tuple[SourceDocument, ...]
    scope: ThreadScope
    snapshot: DatamodelSnapshotRef
    materials: Mapping[str, DocumentRef]


ContextProvider = Callable[[ContextRequest], Awaitable[JsonValue]]


def resolve_material_references(
    request: ContextRequest,
    scope: ThreadScope,
    documents: tuple[SourceDocument, ...],
    selection: Mapping[str, DocumentRef],
    source_limit: int,
) -> dict[str, DocumentRef]:
    """Merge named material choices within the selected run's source envelope."""
    if request.scope != scope or request.documents != documents:
        raise InvalidRequest(
            "Material context differs from its run", code="pipeline.material_context"
        )
    references = dict(request.materials)
    if len(selection) > source_limit:
        raise InvalidRequest(
            "Too many material aliases for installed source policy",
            code="pipeline.material_limit",
        )
    for alias, reference in selection.items():
        if alias in references and references[alias] != reference:
            raise InvalidRequest(
                "Material alias names different revisions",
                code="pipeline.material_alias",
            )
        references[alias] = reference
        if any(
            (
                source.document.project_id,
                source.document.corpus_id,
                source.document.document_id,
            )
            == (reference.project_id, reference.corpus_id, reference.document_id)
            and source.document != reference
            for source in documents
        ):
            raise InvalidRequest(
                "A supporting revision cannot replace its primary source",
                code="pipeline.material_primary_revision",
            )
    if (
        selection
        and len(set(references.values()) | {source.document for source in documents})
        > source_limit
    ):
        raise InvalidRequest(
            "Too many material sources for installed source policy",
            code="pipeline.material_limit",
        )
    return references


def _text(value: JsonValue) -> str:
    return (
        value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, sort_keys=True)
    )


def _source_values(sources: Mapping[str, JsonValue]) -> dict[str, str]:
    subentries = sources.get("subentry_texts", [])
    return {
        "sources": _text(sources.get("documents", [])),
        "document.header": _text(sources.get("header_text", "")),
        "document.subentries": (
            "\n".join(
                f'Subentry {index}: "{text}"'
                for index, text in enumerate(subentries, 1)
            )
            if isinstance(subentries, list) and subentries
            else "(No subentries)"
        ),
    }


def _static_values(
    context: Mapping[str, JsonValue], schema: dict[str, JsonValue]
) -> dict[str, str]:
    values = {"proposal_schema": _text(schema)}
    for name, value in context.items():
        if isinstance(value, dict):
            markers = value.get("markers")
            if isinstance(markers, dict):
                values.update({key: _text(item) for key, item in markers.items()})
            values[name] = _text(value)
        else:
            values[name] = _text(value)
    sources = context.get("sources")
    if isinstance(sources, dict):
        values.update(_source_values(sources))
    guidelines = context.get("guidelines")
    if isinstance(guidelines, dict):
        values["guidelines"] = _text(guidelines.get("text", ""))
        values["allowed_labels"] = _text(guidelines.get("allowed_labels", []))
        values["category_names"] = _text(guidelines.get("category_names", []))
    ontology = context.get("ontology")
    if isinstance(ontology, dict):
        values["datamodel.relevant"] = _text(ontology.get("text", ontology))
        parts = ontology.get("parts")
        if isinstance(parts, dict):
            for alias, part in parts.items():
                if isinstance(part, dict):
                    values[f"ontology.{alias}"] = _text(part.get("content", ""))
    values.update(_workflow_values(context))
    return values


def _workflow_values(context: Mapping[str, JsonValue]) -> dict[str, str]:
    """Policy, edit scope and instruction render as one workflow fact block."""
    values: dict[str, str] = {}
    policy = context.get("policy")
    if isinstance(policy, dict):
        values["workflow_context"] = _text(policy)
        values["interpretation_policy"] = _text(policy)
        if "intent" in policy:
            values["intent"] = _text(policy["intent"])
    instruction = context.get("instruction")
    if isinstance(instruction, dict):
        values.update({key: _text(value) for key, value in instruction.items()})
    ontology = context.get("ontology")
    workflow: dict[str, JsonValue] = {}
    for part in (
        policy,
        ontology.get("edit") if isinstance(ontology, dict) else None,
        instruction,
    ):
        if isinstance(part, dict):
            workflow.update(part)
    if workflow:
        values["workflow_context"] = _text(workflow)
        values["frozen_constraints"] = _text(workflow)
    return values


def _render_examples(
    step: RecipeStep,
    source: str,
    count: int | None,
    context: Mapping[str, JsonValue],
    registry: StepRegistry,
) -> str:
    """Render an exact example slot with its registered result formatter."""
    examples = context.get("examples", {})
    groups = examples.get("groups", []) if isinstance(examples, dict) else []
    selected = (
        [
            AcceptedExampleGroup.model_validate_json(json.dumps(group))
            for group in groups
        ]
        if isinstance(groups, list)
        else []
    )
    slot = source[9:] if source.startswith("examples.") else None
    result_type = registry.get(step.kind).output.name
    group = next(
        (
            group
            for group in selected
            if (group.slot_id or group.result_type) == slot
            or (slot is None and group.result_type == result_type)
        ),
        None,
    )
    if group is None or not group.examples[:count]:
        return f"(No accepted {slot or result_type} examples provided)"
    formatter = registry.codec(group.result_type).example_formatter
    if formatter is None:
        raise InvalidRequest(
            "Result type has no example formatter", code="recipe.example_formatter"
        )
    return "\n\n".join(
        formatter(index, example)
        for index, example in enumerate(group.examples[:count], 1)
    )


def _freeze_messages(
    step: RecipeStep,
    values: Mapping[str, str],
    context: Mapping[str, JsonValue],
    registry: StepRegistry,
) -> RecipeStep:
    def replace(source: str, count: int | None, original: str) -> str:
        if source.startswith(("input.", "stage.")) or source == "issues":
            return original
        if source == "examples" or source.startswith("examples."):
            text = _render_examples(step, source, count, context, registry)
            return text.replace("{", "{{").replace("}", "}}")
        try:
            value = values[source]
        except KeyError as error:
            raise InvalidRequest(
                f"Missing declared context marker: {source}",
                code="recipe.context_marker_missing",
            ) from error
        return value.replace("{", "{{").replace("}", "}}")

    return step.model_copy(
        update={
            name: tuple(
                message.model_copy(
                    update={"template": replace_markers(message.template, replace)}
                )
                for message in getattr(step, name)
            )
            for name in ("messages", "feedback", "finish")
        }
    )


async def prepare(
    recipe: Recipe,
    documents: tuple[SourceDocument, ...],
    bound_inputs: Mapping[str, StepResult],
    automation: AutomationPolicy | None,
    scope: ThreadScope,
    snapshot: DatamodelSnapshotRef,
    selection: CompletionSelection | None,
    limits: RunLimits,
    contextproviders: Mapping[str, ContextProvider],
    *,
    registry: StepRegistry,
    context_schemas: Mapping[str, type] | None = None,
    run_id: str | None = None,
    temperature: float | None = None,
    project_configuration: ProjectConfigurationRef | None = None,
    context_choice: WorkflowContextChoice | None = None,
    context_reference: ArtifactRef | None = None,
) -> PreparedRun:
    """Prepare the identical immutable plan consumed by preview and execution."""
    automation = recipe.automation if automation is None else automation
    if set(automation.human_steps) - {step.id for step in recipe.steps}:
        raise InvalidRequest(
            "Automation names an unknown step", code="pipeline.automation_step"
        )
    recipe = Recipe.model_validate_json(recipe.model_dump_json())
    documents = tuple(
        SourceDocument.model_validate_json(document.model_dump_json())
        for document in documents
    )
    bound_inputs = {
        alias: StepResult.model_validate_json(result.model_dump_json())
        for alias, result in bound_inputs.items()
    }
    if not documents or any(
        document.document.project_id != scope.project_id for document in documents
    ):
        raise InvalidRequest(
            "Sources must belong to the run project", code="pipeline.source_scope"
        )
    require_applicable_sources(
        recipe.applicability, (document.document for document in documents)
    )
    _check_bound_inputs(recipe, bound_inputs, registry)
    steps = []
    for step in resolve(
        recipe,
        registry,
        {alias: result.reference.kind for alias, result in bound_inputs.items()},
    ):
        spec = registry.get(step.kind)
        context = await _step_context(
            spec,
            ContextRequest(step, documents, scope, snapshot, recipe.materials),
            contextproviders,
            context_schemas or CONTEXT_SCHEMAS,
        )
        _check_context(context, documents, scope, snapshot)
        validate_frozen_tool_context(step.tools, context)
        _check_template_context(step, context, snapshot)
        static = _static_values(
            context,
            TypeAdapter(dict[str, JsonValue]).validate_python(
                spec.output.schema.model_json_schema()
            ),
        )
        frozen = _freeze_messages(step, static, context, registry)
        steps.append(PreparedStep(**frozen.model_dump(), context=context))
    recipe_sha256 = json_sha256(recipe.model_dump(mode="json"))
    prepared = PreparedRun(
        context_reference=context_reference,
        context_choice=context_choice,
        project_configuration=project_configuration,
        run_id=run_id or str(uuid4()),
        scope=scope,
        recipe=recipe,
        recipe_sha256=recipe_sha256,
        snapshot=snapshot,
        documents=documents,
        steps=tuple(steps),
        bound_inputs=dict(bound_inputs),
        selection=selection,
        limits=limits,
        automation=automation,
        input_sha256="",
        temperature=temperature,
    )
    return prepared.model_copy(
        update={"input_sha256": json_sha256(_input_facts(prepared))}
    )


def _check_bound_inputs(
    recipe: Recipe, bound_inputs: Mapping[str, StepResult], registry: StepRegistry
) -> None:
    expected = {
        f"external.{alias}": kind for alias, kind in recipe.external_inputs.items()
    }
    if set(expected) != set(bound_inputs):
        raise InvalidRequest(
            "External input aliases differ from recipe", code="recipe.external_inputs"
        )
    for alias, result in bound_inputs.items():
        result_type = expected[alias]
        if result_type == "*":
            result_type = result.reference.kind
        registry.codec(result_type).decode(result)


async def _step_context(
    spec: StepSpec,
    request: ContextRequest,
    providers: Mapping[str, ContextProvider],
    schemas: Mapping[str, type],
) -> dict[str, JsonValue]:
    """Each step receives only the context it declares, frozen as JSON."""
    context: dict[str, JsonValue] = {}
    for name in spec.needs:
        provider = providers.get(name)
        if provider is None:
            raise InvalidRequest(
                f"Missing context provider: {name}", code="pipeline.context_provider"
            )
        value = await provider(request)
        schema = schemas.get(name)
        if schema is not None:
            adapter: TypeAdapter[Any] = TypeAdapter(schema)
            value = adapter.dump_python(
                adapter.validate_json(json.dumps(value)), mode="json"
            )
        context[name] = TypeAdapter(JsonValue).validate_json(json.dumps(value))
    return context


def _check_context(
    context: Mapping[str, JsonValue],
    documents: tuple[SourceDocument, ...],
    scope: ThreadScope,
    snapshot: DatamodelSnapshotRef,
) -> None:
    """Frozen sources, ontology and examples must match the selected run."""
    sources = context.get("sources")
    if isinstance(sources, dict) and sources.get("documents") != [
        document.model_dump(mode="json") for document in documents
    ]:
        raise InvalidRequest(
            "Source context differs from selected documents",
            code="pipeline.source_context",
        )
    ontology = context.get("ontology")
    if isinstance(ontology, dict):
        base = ontology.get("base")
        if (
            not isinstance(base, dict)
            or base.get("closure_sha256") != snapshot.closure_sha256
        ):
            raise InvalidRequest(
                "Ontology context differs from selected snapshot",
                code="pipeline.snapshot_context",
            )
        verified_base = TypeAdapter(ValidationInput).validate_json(json.dumps(base))
        report_identity(verified_base)
    examples = context.get("examples")
    groups = examples.get("groups") if isinstance(examples, dict) else None
    if isinstance(groups, list):
        for group in groups:
            frozen_group = AcceptedExampleGroup.model_validate_json(json.dumps(group))
            for example in frozen_group.examples:
                require_document_text(example.document, example.source_text)
            if any(
                example.snapshot_sha256 != snapshot.closure_sha256
                or example.document.project_id != scope.project_id
                or example.accepted is None
                for example in frozen_group.examples
            ):
                raise InvalidRequest(
                    "Examples must be accepted in the same snapshot and project",
                    code="pipeline.example_scope",
                )


def _check_template_context(
    step: RecipeStep, context: Mapping[str, JsonValue], snapshot: DatamodelSnapshotRef
) -> None:
    if step.example_slots:
        _check_slot_context(step, context, snapshot)
    if step.ontology_parts:
        ontology = OntologyContext.model_validate_json(
            json.dumps(context.get("ontology"))
        )
        hashes = {source.path: source.sha256 for source in ontology.base.modules}
        if ontology.parts.keys() != step.ontology_parts.keys():
            raise InvalidRequest(
                "Ontology references differ from the recipe",
                code="pipeline.ontology_parts",
            )
        for alias, rule in step.ontology_parts.items():
            part = ontology.parts[alias]
            if (
                part.rule != rule
                or part.closure_sha256 != snapshot.closure_sha256
                or rule.revision not in {"run", snapshot.closure_sha256}
                or any(
                    hashes.get(path) != digest
                    for path, digest in part.source_hashes.items()
                )
            ):
                raise InvalidRequest(
                    "Ontology reference differs from selected snapshot",
                    code="pipeline.ontology_part_revision",
                )


def _check_slot_context(
    step: RecipeStep, context: Mapping[str, JsonValue], snapshot: DatamodelSnapshotRef
) -> None:
    examples = context.get("examples")
    groups = examples.get("groups", []) if isinstance(examples, dict) else []
    selected = (
        [
            AcceptedExampleGroup.model_validate_json(json.dumps(group))
            for group in groups
        ]
        if isinstance(groups, list)
        else []
    )
    slots = {group.slot_id: group for group in selected if group.slot_id is not None}
    if slots.keys() != step.example_slots.keys():
        raise InvalidRequest(
            "Example slots differ from the recipe", code="pipeline.example_slots"
        )
    raw_guidelines = context.get("guidelines")
    guidelines = (
        GuidelinesContext.model_validate_json(json.dumps(raw_guidelines))
        if isinstance(raw_guidelines, dict)
        else None
    )
    revision = guidelines.revision_sha256 if guidelines else None
    if revision is None:
        raise InvalidRequest(
            "Consumed guideline revision is unavailable",
            code="pipeline.example_guidelines_unavailable",
        )
    for alias, rule in step.example_slots.items():
        group = slots[alias]
        if (
            group.rule != rule
            or group.result_type != rule.result_type
            or group.ontology_revision_sha256 != snapshot.closure_sha256
            or rule.ontology_revision not in {"run", snapshot.closure_sha256}
            or group.guideline_revision_sha256 != revision
            or rule.guideline_revision not in {"run", revision}
            or group.requested_count is None
            or group.requested_count > rule.max_count
            or any(
                example.accepted is None
                or example.accepted.guideline_revision_sha256 != revision
                for example in group.examples
            )
        ):
            raise InvalidRequest(
                "Example slot differs from selected revisions",
                code="pipeline.example_slot_revision",
            )


def _input_facts(prepared: PreparedRun) -> dict[str, Any]:
    configuration = (
        {
            "project_configuration": prepared.project_configuration.model_dump(
                mode="json"
            )
        }
        if prepared.project_configuration is not None
        else {}
    )
    return (
        configuration
        | (
            {"context_reference": prepared.context_reference.model_dump(mode="json")}
            if prepared.context_reference is not None
            else {}
        )
        | (
            {"context_choice": prepared.context_choice.model_dump(mode="json")}
            if prepared.context_choice is not None
            else {}
        )
        | {
            name: getattr(prepared, name).model_dump(mode="json")
            for name in ("scope", "snapshot", "limits", "automation")
        }
        | {
            "documents": [
                document.model_dump(mode="json") for document in prepared.documents
            ],
            "steps": [step.model_dump(mode="json") for step in prepared.steps],
            "bound_inputs": {
                key: value.model_dump(mode="json")
                for key, value in prepared.bound_inputs.items()
            },
            "selection": prepared.selection.model_dump(mode="json")
            if prepared.selection is not None
            else None,
            "temperature": prepared.temperature,
            "recipe_sha256": prepared.recipe_sha256,
        }
    )


def verify_prepared(prepared: PreparedRun) -> None:
    """Recheck the frozen plan identity before rendering or executing it."""
    if json_sha256(prepared.recipe.model_dump(mode="json")) != prepared.recipe_sha256:
        raise IntegrityViolation("Prepared recipe hash differs from its recipe")
    if json_sha256(_input_facts(prepared)) != prepared.input_sha256:
        raise IntegrityViolation("Prepared input hash differs from its frozen inputs")
    if set(prepared.automation.human_steps) - {
        step.id for step in prepared.recipe.steps
    }:
        raise InvalidRequest(
            "Automation names an unknown step", code="pipeline.automation_step"
        )


def render(step: PreparedStep, inputs: Mapping[str, StepResult]) -> tuple[Message, ...]:
    """Insert results into already frozen templates without interpreting their text."""

    def replace(source: str, count: int | None, original: str) -> str:
        if not source.startswith(("input.", "stage.")) or count is not None:
            raise IntegrityViolation(f"Unresolved prepared marker: {source}")
        try:
            port = source[6:]
            if source.startswith("stage."):
                port = next(
                    name for name, producer in step.inputs.items() if producer == port
                )
            return _text(inputs[port].payload).replace("{", "{{").replace("}", "}}")
        except (KeyError, StopIteration) as error:
            raise IntegrityViolation("Prepared input is missing") from error

    messages = []
    for message in step.messages:
        placeholders(message.template)
        rendered = replace_markers(message.template, replace)
        messages.append(
            Message(
                role=message.role,
                content=rendered.replace("{{", "{").replace("}}", "}"),
            )
        )
    return tuple(messages)


def _followup(
    step: PreparedStep, name: str, issues: tuple[Issue, ...] = ()
) -> tuple[Message, ...]:
    detail = "\n".join(
        f"{issue.location}: {issue.code}: {issue.message}" for issue in issues
    )

    def replace(source: str, count: int | None, original: str) -> str:
        if source != "issues" or count is not None:
            raise IntegrityViolation(f"Unresolved prepared followup marker: {source}")
        return detail.replace("{", "{{").replace("}", "}}")

    return tuple(
        Message(
            role=message.role,
            content=replace_markers(message.template, replace)
            .replace("{{", "{")
            .replace("}}", "}"),
        )
        for message in getattr(step, name)
    )


def render_feedback(
    step: PreparedStep, issues: tuple[Issue, ...]
) -> tuple[Message, ...]:
    return _followup(step, "feedback", issues)


def render_finish(step: PreparedStep) -> tuple[Message, ...]:
    return _followup(step, "finish")
