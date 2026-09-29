import yaml from "js-yaml";
import { ApiClient } from "../api/client";
import { DocumentRef } from "../types/documentRef";

export type RecipeTask = "annotation" | "datamodel";
export interface PersonalRecipeChoice { owner_id: string; set_id: string; commit_sha: string }
export interface RecipeMessage { role: "system" | "developer" | "user"; template: string }
export interface RecipeStage {
  id: string; parser: "annotation" | "cq" | "plan" | "model" | "tbox" | "abox" | "shacl" | "verify_abox" | "ai_review";
  validator: "annotation" | "cq" | "plan" | "model" | "tbox" | "abox" | "shacl" | "verify_abox" | "ai_review";
  depends_on?: string[]; inputs?: Record<string, string>; tools?: string[]; messages: RecipeMessage[];
  review_after?: boolean;
}
export interface RecipeBasedOn { display_name: string; components: Array<{
  role: "annotation" | "modelling"; source: RecipeSource; prompt_sha256: string }> }
export interface RecipeSet { schema_version: 1 | 2; id: string; stages: RecipeStage[]; based_on?: RecipeBasedOn;
  blocks?: Record<string, string>; materials?: Record<string, DocumentRef>;
  external_inputs?: Record<string, string> }
export interface RecipeStageType { type: RecipeStage["parser"]; output: string;
  execution_mode?: "provider" | "deterministic";
  inputs: Array<{ name: string; accepts: string; required: boolean;
    saved_artifact?: boolean; external_sources?: Array<{ id: string; label: string }> }>; tools: string[];
  starter_messages?: RecipeMessage[] }
export interface RecipeSource { repository: string; commit_sha: string; path: string; scope: string; owner_id?: string | null }
export interface RecipeStarter { id: string; display_name: string; description: string; last_changed_at: string | null;
  modified_status: "verified" | "unknown"; components: Array<{ role: "annotation" | "modelling";
    source: RecipeSource; prompt_sha256: string; last_changed_at: string | null }>; prompt_set: RecipeSet }
export interface RecipeStarterOmission { id: string; reason: string }

export function upgradeModellingRecipe(recipe: RecipeSet, types: RecipeStageType[]): RecipeSet {
  if (recipe.schema_version === 2) return copyRecipe(recipe, false);
  const previous = new Map<string, RecipeStage>();
  const stages = recipe.stages.map(stage => {
    const inputs: Record<string, string> = {};
    const messages = stage.messages.map(message => ({ ...message, template: message.template.replace(
      /\{stage\.([a-z][a-z0-9_-]*)\.output\}/g, (_marker, id: string) => {
        const producer = previous.get(id);
        if (!producer || !stage.depends_on?.includes(id)) throw new Error("recipeCompositionUnsupported");
        const output = types.find(type => type.type === producer.parser)?.output;
        const port = types.find(type => type.type === stage.parser)?.inputs.find(input => input.accepts === output)?.name;
        if (!port) throw new Error("recipeCompositionUnsupported");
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
  source: Partial<RecipeSource> & { commit_sha: string; scope: string } | null;
  content: string; prompt_set: RecipeSet; blob_sha?: string | null;
  can_write?: boolean; write_reason?: string | null;
}
export interface RecipePreview {
  task: RecipeTask; prompt_sha256: string; prompt_set: RecipeSet;
}

export function savedInputAliases(stages: readonly RecipeStage[]): Set<string> {
  return new Set(stages.flatMap(stage => Object.values(stage.inputs ?? {}))
    .filter(producer => producer.startsWith("external.")).map(producer => producer.slice(9)));
}

export function recipeContent(recipe: RecipeSet): string { return yaml.dump(recipe, { lineWidth: -1, noRefs: true }); }
export function copyRecipe(recipe: RecipeSet, rename = true): RecipeSet {
  return { ...recipe, id: rename ? `${recipe.id}_custom`.slice(0, 80) : recipe.id,
    blocks: recipe.blocks ? { ...recipe.blocks } : undefined,
    external_inputs: recipe.external_inputs ? { ...recipe.external_inputs } : undefined,
    materials: recipe.materials ? Object.fromEntries(Object.entries(recipe.materials).map(([alias, ref]) =>
      [alias, { ...ref }])) : undefined,
    stages: recipe.stages.map(stage => ({
    ...stage, ...(recipe.schema_version === 1 ? { depends_on: [...(stage.depends_on ?? [])] } : { depends_on: undefined }),
    tools: [...(stage.tools ?? [])], inputs: stage.inputs ? { ...stage.inputs } : undefined,
    messages: stage.messages.map(message => ({ ...message })),
  })) };
}

interface PromptToken { start: number; end: number; source: string; count: number | null; raw: string }

/** Mirrors the server's token order: escaped braces consume first, then active markers. */
function promptTokens(template: string): PromptToken[] {
  const part = /\{\{|\}\}|\{([a-z][a-z0-9_.]*)(?::(\d+))?\}/g;
  const tokens: PromptToken[] = [];
  let match: RegExpExecArray | null;
  while ((match = part.exec(template))) if (match[1]) tokens.push({
    start: match.index, end: part.lastIndex, source: match[1],
    count: match[2] ? Number(match[2]) : null, raw: match[0],
  });
  return tokens;
}

function expandRecipeBlocks(template: string, blocks: RecipeSet["blocks"]): string {
  let expanded = "";
  let previous = 0;
  for (const token of promptTokens(template)) {
    expanded += template.slice(previous, token.start);
    expanded += token.source.startsWith("block.") ?
      blocks?.[token.source.slice(6)] ?? token.raw : token.raw;
    previous = token.end;
  }
  return expanded + template.slice(previous);
}

export function rewriteRecipeMarker(template: string, marker: string, replacement: string): string {
  let result = "";
  let previous = 0;
  for (const token of promptTokens(template)) {
    result += template.slice(previous, token.start);
    result += token.raw === marker ? replacement : token.raw;
    previous = token.end;
  }
  return result + template.slice(previous);
}

export function recipeTemplateUsesMarker(template: string, marker: string): boolean {
  return promptTokens(template).some(token => token.raw === marker);
}

export function removeRecipeMarker(template: string, marker: string): string {
  return rewriteRecipeMarker(template, marker, "");
}

/** One-level block expansion for editor affordances only; preview validates the recipe. */
export function recipeMessagesUseMarker(messages: RecipeMessage[], blocks: RecipeSet["blocks"], marker: string): boolean {
  return messages.some(message => promptTokens(expandRecipeBlocks(message.template, blocks))
    .some(token => token.raw === marker));
}

export function recipeMessagesUseBlockMarker(messages: RecipeMessage[], blocks: RecipeSet["blocks"], marker: string): boolean {
  return messages.some(message => promptTokens(message.template).some(token => token.source.startsWith("block.") &&
    promptTokens(blocks?.[token.source.slice(6)] ?? "").some(part => part.raw === marker)));
}

/** Display-only count; the server validates markers and selects the frozen pool. */
export function recipeExplicitExampleMax(recipe: RecipeSet): number | null {
  const counts = new Map<string, number>();
  let hasBare = false;
  for (const stage of recipe.stages) for (const message of stage.messages) {
    for (const token of promptTokens(expandRecipeBlocks(message.template, recipe.blocks)))
      if (["examples", "examples.annotation", "examples.datamodel"].includes(token.source)) {
        if (token.source === "examples" && token.count === null) hasBare = true;
        else if (token.count !== null) {
          const task = token.source === "examples.datamodel" ? "datamodel" : "annotation";
          counts.set(task, Math.max(counts.get(task) ?? 0, token.count));
        }
      }
  }
  return hasBare || !counts.size ? null : Array.from(counts.values()).reduce((sum, count) => sum + count, 0);
}
export function insertRecipeStage(recipe: RecipeSet, source: RecipeStage, definition: RecipeStageType,
  types: RecipeStageType[]): RecipeSet {
  if (recipe.schema_version !== 2) throw new Error("recipeCompositionUnsupported");
  const existing = new Set(recipe.stages.map(stage => stage.id));
  let number = 2;
  while (existing.has(`${definition.type}_${number}`)) number += 1;
  const firstPlan = recipe.stages.findIndex(stage => stage.parser === "plan");
  const insertion = (["model", "verify_abox", "ai_review"] as RecipeStage["parser"][]).includes(definition.type) ? recipe.stages.length :
    (definition.type === "annotation" || definition.type === "cq") && firstPlan >= 0 ? firstPlan : recipe.stages.length - 1;
  const prior = recipe.stages.slice(0, insertion);
  const inputs: Record<string, string> = {};
  for (const port of definition.inputs) {
    const producer = [...prior].reverse().find(stage =>
      types.find(type => type.type === stage.parser)?.output === port.accepts);
    const used = recipeMessagesUseMarker(source.messages, recipe.blocks, `{input.${port.name}}`);
    if (producer && (port.required || used)) inputs[port.name] = producer.id;
    else if (port.required || used) throw new Error("recipeCompositionUnsupported");
  }
  const { review_after: _sourceReviewAfter, ...sourceDefaults } = source;
  const stage: RecipeStage = { ...sourceDefaults, id: `${definition.type}_${number}`, parser: definition.type,
    validator: definition.type, depends_on: undefined, inputs, tools: [...(source.tools ?? [])],
    messages: source.messages.map(message => ({ ...message })) };
  for (const port of definition.inputs) if (definition.execution_mode !== "deterministic" && inputs[port.name] &&
    !recipeMessagesUseMarker(stage.messages, recipe.blocks, `{input.${port.name}}`))
    stage.messages.push({ role: "user", template: `{input.${port.name}}` });
  const following = recipe.stages.slice(insertion).map((next, index) => {
    if (definition.type !== "cq" || index !== 0 || next.parser !== "plan" || next.inputs?.cqs) return next;
    return { ...next, inputs: { ...next.inputs, cqs: stage.id }, messages: [
      ...next.messages, { role: "user" as const, template: "Proposed competency questions:\n{input.cqs}" },
    ] };
  });
  return { ...recipe, stages: [...prior, stage, ...following] };
}
export const recipeApi = (api: ApiClient) => ({
  default: (task: RecipeTask) => api.get<RecipeDocument>(`/api/prompt-sets/default?task=${task}`),
  starters: (task: RecipeTask) => api.get<{ items: RecipeStarter[]; omitted?: RecipeStarterOmission[] }>(
    `/api/prompt-sets/starters?task=${task}`),
  catalog: (task: RecipeTask, cursor?: string) => {
    const params = new URLSearchParams({ task });
    if (cursor) params.set("cursor", cursor);
    return api.get<{ items: Array<{ set_id: string; source: { commit_sha: string };
      prompt_sha256: string; blob_sha: string }>; next_cursor: string | null }>(`/api/prompt-sets/personal?${params}`);
  },
  stageTypes: (task: RecipeTask) => api.get<{ items: RecipeStageType[] }>(`/api/prompt-sets/stage-types?task=${task}`),
  personal: (task: RecipeTask, ownerId: string, setId: string, commitSha?: string) => {
    const params = new URLSearchParams({ task });
    if (commitSha) params.set("commit_sha", commitSha);
    return api.get<RecipeDocument>(
      `/api/prompt-sets/personal/${encodeURIComponent(ownerId)}/${encodeURIComponent(setId)}?${params}`);
  },
  preview: (task: RecipeTask, content: string) => api.post<RecipePreview>("/api/prompt-sets/preview", { task, content }),
  save: (task: RecipeTask, setId: string, content: string, expectedBlobSha: string | null) =>
    api.put<{ source: RecipeSource; blob_sha: string }>(
      `/api/prompt-sets/personal/${encodeURIComponent(setId)}?task=${task}`,
      { content, expected_blob_sha: expectedBlobSha }),
});
