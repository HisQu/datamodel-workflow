"""Scoped presentation metadata, independent of Git and executable run revisions."""

import json
from typing import Any
from pymongo.errors import DuplicateKeyError
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.pipeline.recipe_graph import RecipeGraph
from datamodel_workflow.pipeline.recipe_layout import RecipeLayout, LayoutRevision
from datamodel_workflow.threads.pipeline import PipelineConflict


class RecipeLayouts:
    def __init__(self, database: Any) -> None:
        self.collection = database["recipe_layouts"]

    @staticmethod
    def _key(scope: ThreadScope, graph: RecipeGraph) -> dict[str, str]:
        return {
            "_id": json_sha256(
                {
                    **scope.model_dump(mode="json"),
                    "semantic_sha256": graph.semantic_sha256,
                }
            ),
            **scope.model_dump(),
            "semantic_sha256": graph.semantic_sha256,
        }

    async def read(self, scope: ThreadScope, graph: RecipeGraph) -> LayoutRevision:
        row = await self.collection.find_one(self._key(scope, graph))
        return LayoutRevision.model_validate_json(
            json.dumps(
                {"semantic_sha256": graph.semantic_sha256, "revision": 0, "layout": {}}
                if row is None
                else {
                    key: row[key] for key in ("semantic_sha256", "revision", "layout")
                }
            )
        )

    async def save(
        self,
        scope: ThreadScope,
        graph: RecipeGraph,
        expected_revision: int,
        layout: RecipeLayout,
        *,
        semantic_sha256: str,
    ) -> LayoutRevision:
        layout.require_graph(graph, semantic_sha256)
        key = self._key(scope, graph)
        saved = LayoutRevision(
            semantic_sha256=graph.semantic_sha256,
            revision=expected_revision + 1,
            layout=layout,
        )
        if expected_revision == 0:
            try:
                await self.collection.insert_one(
                    {**key, **saved.model_dump(mode="json")}
                )
            except DuplicateKeyError:
                raise PipelineConflict("Recipe layout revision changed") from None
        else:
            result = await self.collection.update_one(
                {**key, "revision": expected_revision},
                {"$set": saved.model_dump(mode="json")},
            )
            if not result.matched_count:
                raise PipelineConflict("Recipe layout revision changed")
        return saved
