"""Typed projection of the existing ordered recipe contract."""

from typing import Annotated, Literal
from pydantic import Field
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.steps.registry import StepRegistry
from .models import PreparedRun, Recipe
from .recipes import resolve, resolve_output_type
from .recipe_graph_inputs import (
    GraphInputNode,
    context_input_node,
    material_input_nodes,
    saved_input_nodes,
    step_input_feeds,
)
from .context import verify_prepared


class GraphPort(FrozenModel):
    types: tuple[str, ...]
    required: bool


class GraphNode(FrozenModel):
    node_type: Literal["function"] = "function"
    id: str
    ordinal: int
    kind: str
    mode: Literal["ai", "computed", "human"]
    inputs: dict[str, GraphPort]
    output: str
    needs: tuple[str, ...]
    additional_inputs: GraphPort | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class GraphEdge(FrozenModel):
    producer: str
    consumer: str
    port: str
    result_type: str
    edge_type: Literal["result", "context", "selection"] = "result"
    selection: str | None = Field(default=None, exclude_if=lambda value: value is None)


class RecipeGraph(FrozenModel):
    recipe: Recipe
    semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    nodes: tuple[
        Annotated[GraphNode | GraphInputNode, Field(discriminator="node_type")], ...
    ]
    edges: tuple[GraphEdge, ...]
    external_inputs: dict[str, str]

    @property
    def node_ids(self) -> set[str]:
        return {node.id for node in self.nodes}


def recipe_graph(
    recipe: Recipe,
    registry: StepRegistry,
    *,
    prepared: PreparedRun | None = None,
) -> RecipeGraph:
    if prepared is not None and prepared.recipe != recipe:
        raise InvalidRequest(
            "Frozen inputs belong to another recipe", code="recipe.graph_prepared"
        )
    if prepared is not None:
        verify_prepared(prepared)
    input_nodes = {node.id: node for node in saved_input_nodes(recipe, prepared)}
    types = {node.id: node.output for node in input_nodes.values()}
    external_types = {
        alias: types[f"external.{alias}"] for alias in recipe.external_inputs
    }
    steps = resolve(recipe, registry, input_types=types)
    contexts = {
        name: context_input_node(recipe, name, prepared)
        for name in dict.fromkeys(
            name for step in steps for name in registry.get(step.kind).needs
        )
    }
    materials = material_input_nodes(recipe)
    input_nodes.update(
        (node.id, node) for node in (*contexts.values(), *materials.values())
    )
    nodes = []
    edges: list[GraphEdge] = []
    for ordinal, step in enumerate(steps):
        spec = registry.get(step.kind)
        output = resolve_output_type(step, spec, types, external_types)
        nodes.append(
            GraphNode(
                id=step.id,
                ordinal=ordinal,
                kind=step.kind,
                mode=spec.mode,
                inputs={
                    name: GraphPort(types=port.types, required=port.required)
                    for name, port in {
                        **spec.inputs,
                        **{
                            name: spec.input_port(name)
                            for name in step.inputs
                            if name not in spec.inputs
                        },
                    }.items()
                    if port is not None
                },
                output=output,
                needs=spec.needs,
                additional_inputs=(
                    GraphPort(types=spec.additional_inputs.types, required=False)
                    if spec.additional_inputs is not None
                    else None
                ),
            )
        )
        edges.extend(
            GraphEdge(
                producer=producer,
                consumer=step.id,
                port=port,
                result_type=types[producer],
            )
            for port, producer in step.inputs.items()
        )
        types[step.id] = output
        for feed in step_input_feeds(
            step, ordinal, spec.needs, prepared, contexts, materials
        ):
            input_nodes[feed.node.id] = feed.node
            edges.append(
                GraphEdge(
                    producer=feed.node.id,
                    consumer=step.id,
                    port=feed.context,
                    result_type=feed.node.output,
                    edge_type="selection" if feed.selection is not None else "context",
                    selection=feed.selection,
                )
            )
    return RecipeGraph(
        recipe=recipe,
        semantic_sha256=json_sha256(recipe.model_dump(mode="json")),
        nodes=(*input_nodes.values(), *nodes),
        edges=tuple(edges),
        external_inputs=recipe.external_inputs,
    )
