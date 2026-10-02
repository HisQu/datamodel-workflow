"""Presentation contracts; never included in semantic recipe or run identity."""

from pydantic import Field
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.errors import InvalidRequest
from .recipe_graph import RecipeGraph


class NodePosition(FrozenModel):
    x: float = Field(allow_inf_nan=False)
    y: float = Field(allow_inf_nan=False)


class Viewport(NodePosition):
    zoom: float = Field(gt=0, allow_inf_nan=False)


class RecipeLayout(FrozenModel):
    positions: dict[str, NodePosition] = Field(default_factory=dict)
    collapsed: tuple[str, ...] = ()
    viewport: Viewport | None = None

    def require_graph(self, graph: RecipeGraph, semantic_sha256: str) -> None:
        if semantic_sha256 != graph.semantic_sha256:
            raise InvalidRequest(
                "Recipe identity changed", code="recipe.layout_identity"
            )
        if (set(self.positions) | set(self.collapsed)) - graph.node_ids:
            raise InvalidRequest(
                "Layout names an unknown graph node", code="recipe.layout_node"
            )
        if len(self.collapsed) != len(set(self.collapsed)):
            raise InvalidRequest(
                "Collapsed nodes must be unique", code="recipe.layout_node"
            )


class LayoutRevision(FrozenModel):
    semantic_sha256: str
    revision: int = Field(ge=0)
    layout: RecipeLayout
