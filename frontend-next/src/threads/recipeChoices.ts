import type { components } from "../api/schema.generated";

export type RecipeChoice = components["schemas"]["PromptStarter"];
export type RecipeSource = components["schemas"]["PromptSource"];

export function recipeChoiceKey(choice: RecipeChoice) {
  const source = choice.source;
  return JSON.stringify([choice.recipe_id, source.scope, source.owner_id ?? null, source.repository, source.path, source.commit_sha]);
}

export function sameRecipeSource(left: RecipeSource, right: RecipeSource): boolean {
  return left.scope === right.scope && left.owner_id === right.owner_id && left.repository === right.repository
    && left.path === right.path && left.commit_sha === right.commit_sha;
}
