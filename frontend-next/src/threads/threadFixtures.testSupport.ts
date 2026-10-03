import type { components } from "../api/schema.generated";
import type { PreparedRun, RecordedRun, RunNode, RunNodes, StepResult, StepView, Thread } from "./threadTypes";

export const account: components["schemas"]["UserOut"] = { id: "owner", username: "Ada", email: "ada@example.test", email_verified: true };
export const thread: Thread = {
  thread_id: "thread", owner_id: "owner", project_id: "project", recipe_id: "model-review", branch: "main",
  intent: "Check the recorded model", revision: 7, status: "paused", items: [], document_ids: ["doc"],
  prepared: { type: "prepared", run_id: "run", input_sha256: "input", payload_sha256: "payload", closure_sha256: "closure" },
};
export const target: StepResult = {
  reference: { kind: "model", producer_id: "model", sha256: "model-hash", origin: { thread_id: "thread", attempt_id: "run", item_id: "checkpoint", stage_id: "model", sha256: "model-hash" } },
  payload: { summary: "A model draft", tbox: "@prefix ex: <https://example.test/> .", abox: "", shapes: "" },
  report: { valid: true, issues: [] },
};
export const reviewStep: StepView = { kind: "review", mode: "human", inputs: { target: { types: ["model"], required: true } }, output: "decision", needs: [] };
export const pendingNode: RunNode = {
  id: "review-model", ordinal: 1, kind: "review", mode: "human", output_type: "decision", status: "needs_input",
  actor_id: null, actor_mode: null, automatic_when_valid: false, awaiting_actor_id: "owner", output: null,
  action: null, calls: [], check_evidence: null, created_at: null, reason: "A reviewer decision is required", report: null, software: null,
};
export const nodes: RunNodes = { nodes: [pendingNode], edges: [], inputs: [], input_sha256: "input", recipe_sha256: "recipe", run_id: "run", status: "paused", pending_step_id: "review-model", reason: "A reviewer decision is required", selection: null };
export const prepared: PreparedRun = {
  run_id: "run", input_sha256: "input", recipe_sha256: "recipe", automation: { automatic_acceptance: false }, documents: [], limits: {},
  scope: { owner_id: "owner", project_id: "project" }, snapshot: { closure_sha256: "closure", commit_sha: "commit" }, selection: null,
  recipe: { id: "model-review", source: { scope: "default", repository: "recipes", path: "model.md", commit_sha: "recipe-commit" }, steps: [{ id: "model", kind: "model" }, { id: "review-model", kind: "review", inputs: { target: "model" } }] },
  steps: [{ id: "model", kind: "model" }, { id: "review-model", kind: "review", inputs: { target: "model" } }],
};
export const recording: RecordedRun = { prepared, checkpoints: [{
  run_id: "run", ordinal: 0, step_id: "model", result: target, report: { valid: true }, actor_id: "recorded-model", actor_mode: "software", action: null,
  created_at: "2026-10-03T10:00:00Z", calls_used: 1, elapsed_seconds: 2, estimated_tokens_used: 10, input_sha256: "input",
  sampling_by_call: [], transcript: [{ role: "assistant", content: "Recorded model response" }], turns: [], usage_by_call: [],
}] };
export const publicThread: components["schemas"]["PublicThreadView"] = {
  _id: "thread", owner_id: "owner", project_id: "project", branch: "main", task: "datamodel", status: "needs_review", revision: 7,
  created_at: "2026-10-03T09:00:00Z", updated_at: "2026-10-03T10:00:00Z", current_attempt_id: "run", current_draft: null, documents: [], lane: "interactive",
};
export const events: components["schemas"]["ThreadEventsView"] = {
  thread: publicThread, next_sequence: 7, items: [{ _id: "created", item_id: "created", thread_id: "thread", sequence: 1, created_at: "2026-10-03T09:00:00Z", type: "recorded_event", body: { actor_id: "owner", event: { type: "created", intent: "Check the recorded model", recipe_id: "model-review", branch: "main", documents: [] } } }],
};
export const continuation: components["schemas"]["ContinuationPreview"] = {
  schema_version: 1, original_intent: { thread_id: "thread", item_id: "intent", text: "Check the recorded model" },
  pending_notes: [{ thread_id: "thread", item_id: "note", text: "Carry the correction" }], active_corrections: [], current_draft: null, questions: [], unresolved: ["A decision is still required"],
  source_refs: [{ project_id: "project", corpus_id: "corpus", document_id: "doc", revision: "source-r1", text_sha256: "source-hash" }],
};
export const starters: components["schemas"]["PromptStarterPage"] = { omitted: [], items: [{
  id: "model-review", name: "Model review", display_name: "Model review", description: "Review an exact model", recipe_id: "model-review", result_types: ["model", "decision"],
  components: [], last_changed_at: null, modified_status: "verified", prompt_set: prepared.recipe, source: prepared.recipe.source,
}] };
