"""Authorized recipe inspection using the existing pinned source and resolver."""

import asyncio
from pydantic import ValidationError
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.generation.prompts import PersonalPromptChoice
from datamodel_workflow.pipeline.recipes import load_recipe
from datamodel_workflow.pipeline.recipe_graph import RecipeGraph, recipe_graph
from .pipeline import PipelineRuntime
from .prompt_repository import read_pinned_prompt


class RecipeEditor:
    def __init__(self, runtime: PipelineRuntime) -> None:
        self.runtime = runtime

    async def graph(
        self,
        recipe_id: str,
        scope: ThreadScope,
        personal_commit: str | None = None,
        content: str | None = None,
        repository: str | None = None,
        commit_sha: str | None = None,
    ) -> RecipeGraph:
        try:
            choice = (
                PersonalPromptChoice(
                    owner_id=scope.owner_id,
                    set_id=recipe_id,
                    commit_sha=personal_commit,
                )
                if personal_commit is not None
                else None
            )
        except ValidationError:
            raise InvalidRequest(
                "Select a valid personal recipe revision.",
                code="prompt.personal_identity_invalid",
            ) from None
        source = await asyncio.to_thread(
            self.runtime.recipe_source_for,
            choice,
            recipe_id,
            scope=scope,
            repository=repository,
            commit_sha=commit_sha,
        )
        recipe = load_recipe(
            content
            if content is not None
            else await asyncio.to_thread(read_pinned_prompt, source),
            source,
        )
        if recipe.id != recipe_id:
            raise InvalidRequest(
                "Recipe differs from selected ID", code="thread.recipe_identity"
            )
        return recipe_graph(recipe, self.runtime.registry)
