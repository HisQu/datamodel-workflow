import yaml from "js-yaml";
import { ApiClient } from "../api/client";

export type RecipeTask = "annotation" | "datamodel";
export interface PersonalRecipeChoice { owner_id: string; set_id: string; commit_sha: string }
export interface RecipeMessage { role: "system" | "developer" | "user"; template: string }
export interface RecipeStage {
  id: string; parser: "annotation" | "plan" | "model"; validator: "annotation" | "plan" | "model";
  depends_on?: string[]; tools?: string[]; messages: RecipeMessage[];
}
export interface RecipeSet { schema_version: 1; id: string; stages: RecipeStage[] }
export interface RecipeDocument {
  source: { commit_sha: string; scope: string; owner_id?: string } | null;
  content: string; prompt_set: RecipeSet; blob_sha?: string | null;
  can_write?: boolean; write_reason?: string | null;
}
export interface RecipePreview {
  task: RecipeTask; prompt_sha256: string; prompt_set: RecipeSet;
}

export function recipeContent(recipe: RecipeSet): string { return yaml.dump(recipe, { lineWidth: -1, noRefs: true }); }
export function copyRecipe(recipe: RecipeSet): RecipeSet {
  return { ...recipe, id: `${recipe.id}_custom`.slice(0, 80), stages: recipe.stages.map(stage => ({
    ...stage, depends_on: [...(stage.depends_on ?? [])], tools: [...(stage.tools ?? [])],
    messages: stage.messages.map(message => ({ ...message })),
  })) };
}
export const recipeApi = (api: ApiClient) => ({
  default: (task: RecipeTask) => api.get<RecipeDocument>(`/api/prompt-sets/default?task=${task}`),
  personal: (task: RecipeTask, ownerId: string, setId: string) =>
    api.get<RecipeDocument>(`/api/prompt-sets/personal/${encodeURIComponent(ownerId)}/${encodeURIComponent(setId)}?task=${task}`),
  preview: (task: RecipeTask, content: string) => api.post<RecipePreview>("/api/prompt-sets/preview", { task, content }),
  save: (task: RecipeTask, setId: string, content: string, expectedBlobSha: string | null) =>
    api.put<{ source: { commit_sha: string }; blob_sha: string }>(
      `/api/prompt-sets/personal/${encodeURIComponent(setId)}?task=${task}`,
      { content, expected_blob_sha: expectedBlobSha }),
});
