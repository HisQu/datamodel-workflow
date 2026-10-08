import type { Recording, Result, Run, Schema, Thread } from "./contracts";

export const owner = "fictional-owner";
export const source: Schema["PromptSource"] = { scope: "personal", owner_id: owner, repository: "fictional-recipes", path: "review.yml", commit_sha: "a".repeat(40) };
export const schema3Recipe: { schema_version: 3; id: string; steps: Schema["RecipeStep"][] } = {
  schema_version: 3, id: "review", steps: [{ id: "plan", kind: "plan" }, { id: "draft", kind: "model", inputs: { plan: "plan" } },
    { id: "review", kind: "review", inputs: { target: "draft" } }],
};
export const recipe: Schema["Recipe"] = { id: schema3Recipe.id, steps: schema3Recipe.steps, source };
export const recipes: Schema["PromptStarter"][] = [{ recipe_id: "review", name: "Review fixture", source, prompt_set: recipe,
  id: "review", display_name: "Review fixture", description: "Review fictional evidence", result_types: ["model", "decision"],
  components: [], last_changed_at: null, modified_status: "verified" }];
export const document: Schema["DocumentRef"] = { project_id: "fictional-project", corpus_id: "fictional-corpus", document_id: "fictional-document",
  revision: "source-1", text_sha256: "b".repeat(64) };
export const frozenSource: Schema["SourceDocument"] = { document, source_id: "fictional-source", text: "A fictional letter.",
  segments: [{ document, segment_id: "header", start: 0, end: 19 }] };
export function thread(id: string, revision = 3): Thread {
  return { _id: id, owner_id: owner, project_id: "fictional-project", branch: "fixture", status: "needs_review", task: "datamodel",
    recipe_id: "review", revision, name: `Fixture ${id}`, unread: true, documents: [document], current_attempt_id: "fixture-run",
    current_draft: null, lane: "interactive", created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" };
}
export const run: Run = { thread_id: "one", owner_id: owner, project_id: "fictional-project", branch: "fixture", recipe_id: "review", recipe_source: source,
  status: "paused", revision: 3, items: [], intent: "Review the fictional result", documents: [document], document_ids: [document.document_id],
  prepared: { type: "prepared", run_id: "fixture-run", input_sha256: "c".repeat(64), payload_sha256: "d".repeat(64), closure_sha256: "e".repeat(64) } };
export const proposal: Schema["ModelProposal"] = { summary: "Fictional model result", tbox: "", abox: "", shapes: "" };
export const result: Result = { reference: { kind: "model", producer_id: "draft", sha256: "f".repeat(64), origin: {
  thread_id: "one", attempt_id: "fixture-run", item_id: "result-event", stage_id: "draft", sha256: "f".repeat(64), draft_revision: 2,
} }, payload: proposal, report: { valid: true, issues: [] } };
export const prepared: Schema["PreparedRun"] = { run_id: "fixture-run", scope: { owner_id: owner, project_id: "fictional-project" },
  recipe, input_sha256: "c".repeat(64), recipe_sha256: "d".repeat(64), snapshot: { commit_sha: "a".repeat(40), closure_sha256: "e".repeat(64) },
  automation: { automatic_acceptance: false }, limits: {}, selection: null, documents: [frozenSource], steps: schema3Recipe.steps };
export function checkpoint(value: Result, ordinal = 1): Schema["RecordedCheckpointView"] {
  return { run_id: "fixture-run", step_id: value.reference.producer_id, ordinal, result: value, report: { valid: true, issues: [] },
    actor_id: "fictional-software", actor_mode: "software", action: null, calls_used: 0, elapsed_seconds: 0, estimated_tokens_used: 0,
    input_sha256: "c".repeat(64), transcript: [], turns: [], usage_by_call: [], sampling_by_call: [], created_at: "2026-01-01T00:00:00Z" };
}
const plan: Result = { reference: { kind: "plan", producer_id: "plan", sha256: "1".repeat(64), origin: {
  thread_id: "one", attempt_id: "fixture-run", item_id: "plan-event", stage_id: "plan", sha256: "1".repeat(64), draft_revision: 1,
} }, payload: { summary: "Fictional plan", questions: [] }, report: { valid: true } };
export const recording: Recording = { prepared, checkpoints: [checkpoint(plan, 0), { ...checkpoint(result),
  transcript: [{ role: "assistant", content: "Recorded fictional answer" }] }] };
export const reviewStep: Schema["StepView"] = { kind: "review", output: "decision", mode: "human", needs: [],
  inputs: { target: { types: ["model"], required: true } } };
export const node: Schema["RunNode"] = { id: "review", kind: "review", ordinal: 2, mode: "human", status: "needs_input", awaiting_actor_id: owner,
  output_type: "decision", output: null, actor_id: null, actor_mode: null, action: null, calls: [], automatic_when_valid: false,
  check_evidence: null, software: null, created_at: null, reason: "Review required", report: null };
export const nodes: Schema["RunNodes"] = { run_id: "fixture-run", pending_step_id: "review", nodes: [node], inputs: [], edges: [],
  input_sha256: "c".repeat(64), recipe_sha256: "d".repeat(64), selection: null, reason: "Review required", status: "paused" };
export function events(id = "one"): Schema["ThreadEventsView"] {
  return { thread: thread(id), next_sequence: 3, items: [
    { _id: "created", item_id: "created", thread_id: id, sequence: 1, type: "recorded_event", created_at: "2026-01-01T00:00:00Z",
      body: { actor_id: owner, event: { type: "created", intent: "Created fictional thread", recipe_id: "review", recipe_source: source,
        branch: "fixture", documents: [document] } } },
    { _id: "message", item_id: "message", thread_id: id, sequence: 2, type: "user_message", body: { text: "Fictional request from history" }, created_at: "2026-01-01T00:00:00Z" },
  ] };
}
export const continuation: Schema["ContinuationPreview"] = { schema_version: 1,
  original_intent: { thread_id: "one", item_id: "intent", text: "Review the fictional result" }, pending_notes: [], active_corrections: [],
  current_draft: null, questions: [], unresolved: ["Review the remaining fixture issue"], source_refs: [document] };

const entity: Schema["MergeEntity"] = { iri: "urn:fictional:term", label: "Fictional term", entity_type: "class", labels: [], alt_labels: [], definitions: [],
  superclasses: [], subproperties: [], domains: [], ranges: [], merge_fields: [], triples: [], turtle: "" };
const emptyGraph: Schema["ModelReviewGraph"] = { content: "", sha256: "2".repeat(64), warnings: [],
  entities: { classes: [], objectProperties: [], dataProperties: [], annotationProperties: [] } };
export const modelReview: Schema["ModelReviewReady"] = { status: "ready", reference: result.reference, comparison: null, review_sha256: "3".repeat(64),
  proposal, report: { valid: true }, check_evidence: null, files: [], graph: emptyGraph, snippet: emptyGraph, owned_namespaces: [], plan: null,
  plan_availability: "unavailable", snapshot: prepared.snapshot, shape_additions_nt: "", shape_removals_nt: "", target_module_id: "fictional-module",
  target_module_path: "fictional.ttl", target_documents: [], tbox_additions_nt: "", tbox_removals_nt: "", base_cqs: [], rows: [{ source: entity, candidates: [],
    suggestion: { operation: "reject", target_iri: null, rationale: "Fictional suggestion", confidence: { total: 0, lexical: 0, synonym: 0, structural: null, explanation: "Fictional comparison" } } }] };
export const mergePreview: Schema["ModelMergeReady"] = { status: "ready", reference: result.reference, review_sha256: modelReview.review_sha256,
  conflicts: [], proposal, proposal_sha256: "4".repeat(64), abox_dropped_subjects: [], abox_dropped_triples: 0, abox_transform_skipped: false,
  patch: { added_entities: [], rejected_entities: [entity.iri], entity_mappings: {}, applied_decision_count: 1, staged_additions: [], staged_additions_by_document: {},
    staged_additions_count: 0, staged_removals: [], staged_removals_by_document: {}, staged_removals_count: 0 } };
