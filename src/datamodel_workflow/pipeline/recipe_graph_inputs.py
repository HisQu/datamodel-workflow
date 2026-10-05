"""Typed input declarations projected from the same recipe and frozen context."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import Field, JsonValue

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.corpus.applicability import RecipeApplicability
from datamodel_workflow.knowledge.examples import AcceptedExampleGroup, ExampleSlot
from datamodel_workflow.knowledge.selection import (
    OntologyPartReference,
    ResolvedOntologyPart,
)
from datamodel_workflow.steps.kinds.context import (
    ExamplesContext,
    InstructionContext,
    OntologyContext,
)
from .models import PreparedRun, Recipe, RecipeStep


class GraphSourcesInput(FrozenModel):
    kind: Literal["sources"] = "sources"
    selector: Literal["run"] = "run"
    applicability: RecipeApplicability | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    documents: tuple[DocumentRef, ...] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class GraphOntologyInput(FrozenModel):
    kind: Literal["ontology"] = "ontology"
    selector: Literal["run"] = "run"
    rule: OntologyPartReference | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    snapshot: DatamodelSnapshotRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    resolved: ResolvedOntologyPart | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class GraphExamplesInput(FrozenModel):
    kind: Literal["examples"] = "examples"
    selector: Literal["run"] = "run"
    rule: ExampleSlot | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    groups: dict[str, tuple[AcceptedExampleGroup, ...]] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )


class GraphInstructionInput(FrozenModel):
    kind: Literal["instruction"] = "instruction"
    selector: Literal["run"] = "run"
    values: dict[str, InstructionContext] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )


class GraphMaterialInput(FrozenModel):
    kind: Literal["material"] = "material"
    alias: str
    document: DocumentRef


class GraphSavedResultInput(FrozenModel):
    kind: Literal["saved_result"] = "saved_result"
    alias: str
    declared_type: str
    reference: ArtifactRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class GraphContextInput(FrozenModel):
    kind: Literal["context"] = "context"
    selector: Literal["run"] = "run"
    context_name: str
    values: dict[str, JsonValue] = Field(
        default_factory=dict, exclude_if=lambda value: not value
    )


type GraphInputConfig = (
    GraphSourcesInput
    | GraphOntologyInput
    | GraphExamplesInput
    | GraphInstructionInput
    | GraphMaterialInput
    | GraphSavedResultInput
    | GraphContextInput
)


class GraphInputNode(FrozenModel):
    context_reference: ArtifactRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    node_type: Literal["input"] = "input"
    id: str
    output: str
    config: GraphInputConfig = Field(discriminator="kind")
    recipe_path: str | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


@dataclass(frozen=True)
class InputFeed:
    node: GraphInputNode
    context: str
    selection: str | None = None


def _path(*parts: str | int) -> str:
    return "/" + "/".join(
        str(part).replace("~", "~0").replace("/", "~1") for part in parts
    )


def _contexts(prepared: PreparedRun | None, name: str) -> dict[str, JsonValue]:
    return (
        {step.id: step.context[name] for step in prepared.steps if name in step.context}
        if prepared is not None
        else {}
    )


def _examples(
    prepared: PreparedRun | None, slot: str | None = None
) -> dict[str, tuple[AcceptedExampleGroup, ...]]:
    return {
        step_id: tuple(
            group
            for group in ExamplesContext.model_validate_json(json.dumps(value)).groups
            if slot is None or group.slot_id == slot
        )
        for step_id, value in _contexts(prepared, "examples").items()
    }


def context_input_node(
    recipe: Recipe, name: str, prepared: PreparedRun | None
) -> GraphInputNode:
    configs: dict[str, Callable[[], GraphInputConfig]] = {
        "sources": lambda: GraphSourcesInput(
            applicability=recipe.applicability,
            documents=tuple(source.document for source in prepared.documents)
            if prepared
            else None,
        ),
        "ontology": lambda: GraphOntologyInput(
            snapshot=prepared.snapshot if prepared else None
        ),
        "examples": lambda: GraphExamplesInput(groups=_examples(prepared)),
        "instruction": lambda: GraphInstructionInput(
            values={
                step_id: InstructionContext.model_validate_json(json.dumps(value))
                for step_id, value in _contexts(prepared, "instruction").items()
            }
        ),
    }
    config = (
        configs[name]()
        if name in configs
        else GraphContextInput(context_name=name, values=_contexts(prepared, name))
    )
    return GraphInputNode(
        context_reference=prepared.context_reference if prepared else None,
        id=f"context.{name}",
        output=name,
        config=config,
        recipe_path="/applicability" if name == "sources" else None,
    )


def saved_input_nodes(
    recipe: Recipe, prepared: PreparedRun | None
) -> tuple[GraphInputNode, ...]:
    nodes = []
    for alias, declared in recipe.external_inputs.items():
        binding = f"external.{alias}"
        result = prepared.bound_inputs.get(binding) if prepared else None
        nodes.append(
            GraphInputNode(
                id=binding,
                output=result.reference.kind if result else declared,
                config=GraphSavedResultInput(
                    alias=alias,
                    declared_type=declared,
                    reference=result.reference if result else None,
                ),
                recipe_path=_path("external_inputs", alias),
            )
        )
    return tuple(nodes)


def material_input_nodes(recipe: Recipe) -> dict[str, GraphInputNode]:
    return {
        alias: GraphInputNode(
            id=f"material.{alias}",
            output="source",
            config=GraphMaterialInput(alias=alias, document=document),
            recipe_path=_path("materials", alias),
        )
        for alias, document in recipe.materials.items()
    }


def step_input_feeds(
    step: RecipeStep,
    ordinal: int,
    needs: tuple[str, ...],
    prepared: PreparedRun | None,
    contexts: Mapping[str, GraphInputNode],
    materials: Mapping[str, GraphInputNode],
) -> tuple[InputFeed, ...]:
    feeds = [InputFeed(contexts[name], name) for name in needs]
    for alias, rule in step.example_slots.items():
        groups = _examples(prepared, alias)
        feeds.append(
            InputFeed(
                GraphInputNode(
                    id=f"examples.{step.id}.{alias}",
                    output="examples",
                    config=GraphExamplesInput(
                        rule=rule,
                        groups={step.id: groups[step.id]} if step.id in groups else {},
                    ),
                    recipe_path=_path("steps", ordinal, "example_slots", alias),
                ),
                "examples",
                alias,
            )
        )
    for alias, ontology_rule in step.ontology_parts.items():
        values = _contexts(prepared, "ontology")
        resolved = (
            OntologyContext.model_validate_json(json.dumps(values[step.id])).parts[
                alias
            ]
            if step.id in values
            else None
        )
        feeds.append(
            InputFeed(
                GraphInputNode(
                    id=f"ontology.{step.id}.{alias}",
                    output="ontology",
                    config=GraphOntologyInput(
                        rule=ontology_rule,
                        snapshot=prepared.snapshot if prepared else None,
                        resolved=resolved,
                    ),
                    recipe_path=_path("steps", ordinal, "ontology_parts", alias),
                ),
                "ontology",
                alias,
            )
        )
    feeds.extend(
        InputFeed(node, name, alias)
        for alias, node in materials.items()
        for name in needs
        if name in {"sources", "materials"}
    )
    return tuple(feeds)
