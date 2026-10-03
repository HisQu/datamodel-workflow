"""Read the existing recipe graph and exact result history; save layout only."""

from collections.abc import Awaitable, Callable
from fastapi import APIRouter, Depends, Query
from pydantic import Field
from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.generation.prompts import (
    MAX_PROMPT_BYTES,
)
from datamodel_workflow.pipeline.recipe_graph import RecipeGraph
from datamodel_workflow.pipeline.result_lineage import ResultLineage
from datamodel_workflow.datamodel.design.revisions import ProposalDiff
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.recipe_editor import RecipeEditor
from datamodel_workflow.runtime.recipe_layouts import RecipeLayouts
from datamodel_workflow.pipeline.recipe_layout import RecipeLayout, LayoutRevision
from datamodel_workflow.http_transport.errors import (
    domain_errors,
    map_pipeline_error,
)
from .pipeline import RecordedRunView
from .thread_contracts import RequestModel


class ValidateRecipe(RequestModel):
    content: str = Field(min_length=1, max_length=MAX_PROMPT_BYTES)
    personal_commit: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    repository: str | None = Field(default=None, min_length=1, max_length=200)
    commit_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")


class SaveLayout(RequestModel):
    expected_revision: int = Field(ge=0, strict=True)
    semantic_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    layout: RecipeLayout


class ResultDiffRequest(RequestModel):
    before: ArtifactRef
    after: ArtifactRef


def create_recipe_editor_router(
    *,
    service_factory: Callable[[], Awaitable[PipelineRuntime]],
    layout_factory: Callable[[], Awaitable[RecipeLayouts]],
    scope: Callable[..., Awaitable[ThreadScope]],
) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["recipe editor"])

    @router.get("/recipes/{recipe_id}/graph", response_model=RecipeGraph)
    async def read_graph(
        recipe_id: str,
        personal_commit: str | None = None,
        repository: str | None = None,
        commit_sha: str | None = Query(default=None, pattern=r"^[0-9a-f]{40}$"),
        owner: ThreadScope = Depends(scope),
    ) -> RecipeGraph:
        with domain_errors(map_pipeline_error):
            return await RecipeEditor(await service_factory()).graph(
                recipe_id,
                owner,
                personal_commit,
                repository=repository,
                commit_sha=commit_sha,
            )

    @router.post("/recipes/{recipe_id}/validate", response_model=RecipeGraph)
    async def validate(
        recipe_id: str, body: ValidateRecipe, owner: ThreadScope = Depends(scope)
    ) -> RecipeGraph:
        with domain_errors(map_pipeline_error):
            return await RecipeEditor(await service_factory()).graph(
                recipe_id,
                owner,
                body.personal_commit,
                body.content,
                body.repository,
                body.commit_sha,
            )

    @router.get("/recipes/{recipe_id}/layout", response_model=LayoutRevision)
    async def read_layout(
        recipe_id: str,
        personal_commit: str | None = None,
        repository: str | None = None,
        commit_sha: str | None = Query(default=None, pattern=r"^[0-9a-f]{40}$"),
        owner: ThreadScope = Depends(scope),
    ) -> LayoutRevision:
        with domain_errors(map_pipeline_error):
            selected = await RecipeEditor(await service_factory()).graph(
                recipe_id,
                owner,
                personal_commit,
                repository=repository,
                commit_sha=commit_sha,
            )
            return await (await layout_factory()).read(owner, selected)

    @router.put("/recipes/{recipe_id}/layout", response_model=LayoutRevision)
    async def save_layout(
        recipe_id: str,
        body: SaveLayout,
        personal_commit: str | None = None,
        repository: str | None = None,
        commit_sha: str | None = Query(default=None, pattern=r"^[0-9a-f]{40}$"),
        owner: ThreadScope = Depends(scope),
    ) -> LayoutRevision:
        with domain_errors(map_pipeline_error):
            selected = await RecipeEditor(await service_factory()).graph(
                recipe_id,
                owner,
                personal_commit,
                repository=repository,
                commit_sha=commit_sha,
            )
            return await (await layout_factory()).save(
                owner,
                selected,
                body.expected_revision,
                body.layout,
                semantic_sha256=body.semantic_sha256,
            )

    @router.post("/results/lineage", response_model=ResultLineage)
    async def lineage(
        reference: ArtifactRef, owner: ThreadScope = Depends(scope)
    ) -> ResultLineage:
        with domain_errors(map_pipeline_error):
            return await (await service_factory()).result_lineage(reference, owner)

    @router.post("/results/history", response_model=RecordedRunView)
    async def history(
        reference: ArtifactRef, owner: ThreadScope = Depends(scope)
    ) -> RecordedRunView:
        with domain_errors(map_pipeline_error):
            return RecordedRunView.model_validate(
                await (await service_factory()).result_history(reference, owner)
            )

    @router.post("/results/diff", response_model=ProposalDiff)
    async def diff(
        body: ResultDiffRequest, owner: ThreadScope = Depends(scope)
    ) -> ProposalDiff:
        with domain_errors(map_pipeline_error):
            return await (await service_factory()).result_diff(
                body.before, body.after, owner
            )

    return router
