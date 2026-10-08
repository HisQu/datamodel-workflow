import type { RecipeGraph, Schema } from "./types";

export const source: Schema["PromptSource"] = { repository: "demo/recipes", path: "recipes/check.yaml", scope: "default", commit_sha: "a".repeat(40) };
export const document: Schema["DocumentRef"] = { project_id: "demo-project", corpus_id: "fictional-letters", document_id: "letter-7",
  revision: "revision-7", text_sha256: "b".repeat(64) };
export const result: Schema["ArtifactRef"] = { kind: "model", producer_id: "prior-model", sha256: "c".repeat(64),
  origin: { thread_id: "demo-prior", attempt_id: "attempt-prior", item_id: "checkpoint-prior", stage_id: "prior-model", sha256: "c".repeat(64) } };
export const graph: RecipeGraph = { semantic_sha256: "d".repeat(64), external_inputs: { prior: "model" },
  recipe: { id: "check", source, steps: [{ id: "review", kind: "review", inputs: { target: "external.prior" },
    messages: [{ role: "user", template: "Review {input.target}" }] }], external_inputs: { prior: "model" }, blocks: { guide: "Check carefully" } },
  nodes: [
    { node_type: "input", id: "external.prior", output: "model", config: { kind: "saved_result", alias: "prior", declared_type: "model", reference: result } },
    { node_type: "input", id: "context.sources", output: "sources", config: { kind: "sources", documents: [document] } },
    { node_type: "function", id: "review", kind: "review", ordinal: 0, mode: "human", output: "decision", needs: [], inputs: { target: { types: ["model"], required: true } } },
  ], edges: [{ producer: "external.prior", consumer: "review", port: "target", result_type: "model", edge_type: "result" },
    { producer: "context.sources", consumer: "review", port: "sources", result_type: "sources", edge_type: "context" }] };
export const node: Schema["RunNode"] = { id: "review", ordinal: 0, kind: "review", mode: "human", automatic_when_valid: false,
  output_type: "decision", status: "needs_input", output: null, actor_id: null, actor_mode: null, calls: [], software: null, action: null,
  awaiting_actor_id: "demo-owner", report: null, check_evidence: null, created_at: null, reason: "Awaiting review" };
export const thread: Schema["RecipeThread"] = { thread_id: "demo-thread", owner_id: "demo-owner", project_id: "demo-project", branch: "main",
  recipe_id: "check", recipe_source: source, revision: 2, status: "draft", items: [], document_ids: [document.document_id], intent: "Check a fictional letter" };
export const prepared: Schema["RunPreview"] = {
  run_id: "demo-attempt", scope: { owner_id: "demo-owner", project_id: "demo-project" }, recipe: graph.recipe,
  recipe_sha256: "d".repeat(64), input_sha256: "e".repeat(64), snapshot: { commit_sha: "a".repeat(40), closure_sha256: "f".repeat(64) },
  documents: [], steps: [], bound_inputs: {}, selection: null, automation: { automatic_acceptance: false },
  limits: {}, preview_steps: [],
};
