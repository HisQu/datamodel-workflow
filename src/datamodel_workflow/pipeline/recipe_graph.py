"""Typed projection of the existing ordered recipe contract."""

from typing import Literal
from pydantic import Field
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.steps.registry import StepRegistry
from .models import Recipe
from .recipes import resolve, resolve_output_type


class GraphPort(FrozenModel):
    types: tuple[str, ...]
    required: bool


class GraphNode(FrozenModel):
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


class RecipeGraph(FrozenModel):
    recipe: Recipe
    semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]
    external_inputs: dict[str, str]

    @property
    def node_ids(self) -> set[str]:
        return {node.id for node in self.nodes} | {
            f"external.{name}" for name in self.external_inputs
        }


def recipe_graph(recipe: Recipe, registry: StepRegistry) -> RecipeGraph:
    steps = resolve(recipe, registry)
    types = {f"external.{name}": kind for name, kind in recipe.external_inputs.items()}
    nodes = []
    edges: list[GraphEdge] = []
    for ordinal, step in enumerate(steps):
        spec = registry.get(step.kind)
        output = resolve_output_type(step, spec, types, recipe.external_inputs)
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
    return RecipeGraph(
        recipe=recipe,
        semantic_sha256=json_sha256(recipe.model_dump(mode="json")),
        nodes=tuple(nodes),
        edges=tuple(edges),
        external_inputs=recipe.external_inputs,
    )
