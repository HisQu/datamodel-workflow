import yaml from "js-yaml";
import { ApiClient } from "../api/client";

export type RecipeTask = "annotation" | "datamodel";
export interface PersonalRecipeChoice { owner_id: string; set_id: string; commit_sha: string }
export interface RecipeMessage { role: "system" | "developer" | "user"; template: string }
export interface RecipeStage {
  id: string; parser: "annotation" | "plan" | "model"; validator: "annotation" | "plan" | "model";
  depends_on?: string[]; inputs?: Record<string, string>; tools?: string[]; messages: RecipeMessage[];
}
export interface RecipeSet { schema_version: 1 | 2; id: string; stages: RecipeStage[] }
export interface RecipeStageType { type: RecipeStage["parser"]; output: string;
  inputs: Array<{ name: string; accepts: string; required: boolean }>; tools: string[] }

const outputPort = { annotation: "annotations", plan: "plan", model: "prior_model" } as const;

export function upgradeModellingRecipe(recipe: RecipeSet): RecipeSet {
  if (recipe.schema_version === 2) return copyRecipe(recipe, false);
  const previous = new Map<string, RecipeStage>();
  const stages = recipe.stages.map(stage => {
    const inputs: Record<string, string> = {};
    const messages = stage.messages.map(message => ({ ...message, template: message.template.replace(
      /\{stage\.([a-z][a-z0-9_-]*)\.output\}/g, (_marker, id: string) => {
        const producer = previous.get(id);
        if (!producer || !stage.depends_on?.includes(id)) throw new Error("recipeCompositionUnsupported");
        const port = outputPort[producer.parser];
        if (inputs[port] && inputs[port] !== id) throw new Error("recipeCompositionAmbiguous");
        inputs[port] = id;
        return `{input.${port}}`;
      },
    ) }));
    if ((stage.depends_on ?? []).some(id => !Object.values(inputs).includes(id)))
      throw new Error("recipeCompositionUnsupported");
    previous.set(stage.id, stage);
    return { ...stage, depends_on: undefined, inputs, tools: [...(stage.tools ?? [])], messages };
  });
  return { schema_version: 2, id: recipe.id, stages };
}

export interface RecipeDocument {
  source: { commit_sha: string; scope: string; owner_id?: string } | null;
  content: string; prompt_set: RecipeSet; blob_sha?: string | null;
  can_write?: boolean; write_reason?: string | null;
}
export interface RecipePreview {
  task: RecipeTask; prompt_sha256: string; prompt_set: RecipeSet;
}

export function recipeContent(recipe: RecipeSet): string { return yaml.dump(recipe, { lineWidth: -1, noRefs: true }); }
export function copyRecipe(recipe: RecipeSet, rename = true): RecipeSet {
  return { ...recipe, id: rename ? `${recipe.id}_custom`.slice(0, 80) : recipe.id, stages: recipe.stages.map(stage => ({
    ...stage, ...(recipe.schema_version === 1 ? { depends_on: [...(stage.depends_on ?? [])] } : { depends_on: undefined }),
    tools: [...(stage.tools ?? [])], inputs: stage.inputs ? { ...stage.inputs } : undefined,
    messages: stage.messages.map(message => ({ ...message })),
  })) };
}
export const recipeApi = (api: ApiClient) => ({
  default: (task: RecipeTask) => api.get<RecipeDocument>(`/api/prompt-sets/default?task=${task}`),
  catalog: (task: RecipeTask, cursor?: string) => {
    const params = new URLSearchParams({ task });
    if (cursor) params.set("cursor", cursor);
    return api.get<{ items: Array<{ set_id: string; source: { commit_sha: string };
      prompt_sha256: string; blob_sha: string }>; next_cursor: string | null }>(`/api/prompt-sets/personal?${params}`);
  },
  stageTypes: (task: RecipeTask) => api.get<{ items: RecipeStageType[] }>(`/api/prompt-sets/stage-types?task=${task}`),
  personal: (task: RecipeTask, ownerId: string, setId: string) =>
    api.get<RecipeDocument>(`/api/prompt-sets/personal/${encodeURIComponent(ownerId)}/${encodeURIComponent(setId)}?task=${task}`),
  preview: (task: RecipeTask, content: string) => api.post<RecipePreview>("/api/prompt-sets/preview", { task, content }),
  save: (task: RecipeTask, setId: string, content: string, expectedBlobSha: string | null) =>
    api.put<{ source: { commit_sha: string }; blob_sha: string }>(
      `/api/prompt-sets/personal/${encodeURIComponent(setId)}?task=${task}`,
      { content, expected_blob_sha: expectedBlobSha }),
});
