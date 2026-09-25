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

const annotationBinding = (id: string) => `\n\nSelected source annotations:\n{stage.${id}.output}`;
const annotationReference = (id: string) => `{stage.${id}.output}`;

export function addAnnotationStage(recipe: RecipeSet, installed: RecipeSet): RecipeSet {
  const annotation = installed.stages[0];
  const plan = recipe.stages[0];
  if (installed.stages.length !== 1 || annotation.parser !== "annotation" || annotation.validator !== "annotation" ||
      annotation.depends_on?.length || annotation.tools?.length || plan?.parser !== "plan" || plan.depends_on?.length ||
      recipe.stages.some(stage => stage.id === annotation.id)) throw new Error("recipeCompositionUnsupported");
  const userIndex = plan.messages.map(message => message.role).lastIndexOf("user");
  if (userIndex < 0 || recipe.stages.some(stage => stage.messages.some(message =>
    message.template.includes(annotationReference(annotation.id))))) throw new Error("recipeCompositionUnsupported");
  const messages = plan.messages.map((message, index) => index === userIndex ?
    { ...message, template: message.template + annotationBinding(annotation.id) } : { ...message });
  return { ...recipe, stages: [{ ...annotation, messages: annotation.messages.map(message => ({ ...message })) },
    { ...plan, depends_on: [annotation.id], messages }, ...recipe.stages.slice(1)] };
}

export function removeAnnotationStage(recipe: RecipeSet): RecipeSet {
  const annotation = recipe.stages[0];
  const plan = recipe.stages[1];
  if (annotation?.parser !== "annotation" || plan?.parser !== "plan" ||
      plan.depends_on?.length !== 1 || plan.depends_on[0] !== annotation.id) throw new Error("recipeCompositionUnsupported");
  const binding = annotationBinding(annotation.id);
  const userIndex = plan.messages.map(message => message.role).lastIndexOf("user");
  if (userIndex < 0 || !plan.messages[userIndex].template.endsWith(binding) ||
      plan.messages[userIndex].template.slice(0, -binding.length).includes(annotationReference(annotation.id)) ||
      plan.messages.some((message, index) => index !== userIndex && message.template.includes(annotationReference(annotation.id))) ||
      recipe.stages.slice(2).some(stage => stage.depends_on?.includes(annotation.id) ||
        stage.messages.some(message => message.template.includes(annotationReference(annotation.id))))) {
    throw new Error("recipeCompositionBindingChanged");
  }
  const messages = plan.messages.map((message, index) => index === userIndex ?
    { ...message, template: message.template.slice(0, -binding.length) } : { ...message });
  return { ...recipe, stages: [{ ...plan, depends_on: [], messages }, ...recipe.stages.slice(2)] };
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
