import type { ArtifactRef, CandidateView, ExtractionReleaseView, RecipeThread, RecordedRunView, Schema } from "./types";

// Fictional publication and pilot evidence; these tests never contact a service.
export const ownerId = "fictional-owner";
export const branch = "fixture";
const document: Schema["DocumentRef"] = { project_id: "fictional-project", corpus_id: "fictional-corpus", document_id: "fictional-letter",
  revision: "revision-1", text_sha256: "a".repeat(64) };
export const model: Schema["StepResult"] = { reference: { kind: "model", producer_id: "model", sha256: "b".repeat(64), origin: {
  thread_id: "fictional-model-thread", attempt_id: "fictional-model-run", item_id: "model-result", stage_id: "model", sha256: "b".repeat(64), draft_revision: 1,
} }, payload: { summary: "A fictional model", tbox: "", abox: "", shapes: "# Fictional SHACL", shape_removals_nt: "<urn:fictional:a> <urn:fictional:b> <urn:fictional:c> ." }, report: { valid: true } };
export function checkpoint(result: Schema["StepResult"], ordinal = 0): Schema["RecordedCheckpointView"] {
  return { run_id: "fictional-model-run", step_id: result.reference.producer_id, ordinal, result, report: { valid: true },
    actor_id: ownerId, actor_mode: "person", action: null, calls_used: 0, elapsed_seconds: 0, estimated_tokens_used: 0,
    input_sha256: "c".repeat(64), transcript: [], turns: [], usage_by_call: [], sampling_by_call: [], created_at: "2026-01-01T00:00:00Z" };
}
export const recording: RecordedRunView = { prepared: { run_id: "fictional-model-run", scope: { owner_id: ownerId, project_id: "fictional-project" },
  recipe: { id: "fictional-recipe", source: { scope: "default", repository: "fictional/recipes", path: "prompts/fixture.yaml", commit_sha: "d".repeat(40) },
    steps: [{ id: "model", kind: "model" }, { id: "accept-model", kind: "accept", inputs: { target: "model" } }] },
  input_sha256: "c".repeat(64), recipe_sha256: "e".repeat(64), snapshot: { commit_sha: "d".repeat(40), closure_sha256: "f".repeat(64) },
  automation: { automatic_acceptance: false }, limits: {}, selection: null,
  documents: [{ document, source_id: "fictional-source", text: "A fictional letter.", segments: [] }], steps: [],
}, checkpoints: [checkpoint(model), checkpoint({ reference: { kind: "accepted", producer_id: "accept-model", sha256: "1".repeat(64) },
  payload: { target: model.reference, actor_id: ownerId, operation_id: "fictional-acceptance" }, report: { valid: true } }, 1)] };
export const run: RecipeThread = { thread_id: "fictional-model-thread", owner_id: ownerId, project_id: "fictional-project", branch,
  recipe_id: "fictional-recipe", revision: 7, status: "complete", items: [], document_ids: [document.document_id],
  prepared: { type: "prepared", run_id: recording.prepared.run_id, input_sha256: recording.prepared.input_sha256,
    payload_sha256: "2".repeat(64), closure_sha256: "f".repeat(64) } };
export const pilotRef: ArtifactRef = { kind: "extraction", producer_id: "extract", sha256: "3".repeat(64), origin: {
  thread_id: "fictional-pilot-thread", attempt_id: "fictional-pilot-run", item_id: "pilot-result", stage_id: "extract", sha256: "3".repeat(64), draft_revision: 1,
} };
export const pilotRecording: RecordedRunView = { prepared: { ...recording.prepared, run_id: "fictional-pilot-run" }, checkpoints: [
  { ...checkpoint({ reference: pilotRef, payload: {}, report: { valid: true } }), run_id: "fictional-pilot-run" },
  { ...checkpoint({ reference: { kind: "decision", producer_id: "review-extraction", sha256: "4".repeat(64) },
    payload: { target: pilotRef, actor_id: ownerId, decision: "accept" }, report: { valid: true } }, 1), run_id: "fictional-pilot-run" },
] };
export const pilotRun: RecipeThread = { ...run, thread_id: "fictional-pilot-thread", prepared: { ...run.prepared!, run_id: "fictional-pilot-run" } };
export const readiness: Schema["PublicationReadiness"] = { expected_head_sha: "5".repeat(40), expected_revision: run.revision,
  draft_item_id: model.reference.origin!.item_id, draft_revision: 1,
  questions: [{ question_id: "fictional-question", question: "Does this fictional model answer the question?", query: "ASK {?s ?p ?o}", query_kind: "ASK", scope: "document", variables: [] }],
  accepted_fixture_ids: [], existing_questions: [], required_fixture_question_ids: [], shape_review_status: "requires_explicit_review", blockers: [] };
const passed = { status: "passed", detail: "Fictional check" } as const;
export const preparation: Schema["PublicationPreparation"] = { candidate_sha256: "6".repeat(64), acknowledgement_sha256: "7".repeat(64), expected_head_sha: readiness.expected_head_sha,
  source_and_output_hashes: { "fictional.ttl": "8".repeat(64) }, owned_source_review: { "fictional.ttl": "# Fictional candidate bytes" },
  report: { blocking: false, catalogue: passed, cqs: [], input_hashes: {}, regressions: [], report_sha256: "9".repeat(64), robot: passed, shacl: passed,
    shape_suggestions: [], shape_syntax: passed, syntax: passed, tool_versions: {}, unsupported_derivations: [], vocabulary: passed } };
export const receipt: Schema["PublicationReceipt"] = { tag: "1.2.3", commit_sha: "a".repeat(40), candidate_sha256: preparation.candidate_sha256 };
export const candidate: CandidateView = { authority: "draft", release_authorized: false,
  result_reference: { kind: "candidate", producer_id: "published_candidate", sha256: "b".repeat(64) },
  candidate_sha256: "c".repeat(64), snapshot_sha256: "d".repeat(64), policy_sha256: "e".repeat(64), mapping_sha256: "f".repeat(64),
  policy_content: "Fictional policy", mapping_content: "Fictional mapping", recipe_content: "Fictional frozen recipe", cq_count: 1, has_shapes: true, cqs: [],
  publication: { operation_id: "fictional-publication", repository: "fictional/publication", commit_sha: receipt.commit_sha, tag: receipt.tag,
    receipt: { path: "receipt.json", repository: "fictional/publication", commit_sha: receipt.commit_sha, content: "Fictional receipt" } } };
export const release: ExtractionReleaseView = { authority: "released", release_authorized: true,
  result_reference: { kind: "release", producer_id: "released_model", sha256: "1".repeat(64) },
  release: { release_sha256: "2".repeat(64), candidate_sha256: candidate.candidate_sha256, mapping_sha256: candidate.mapping_sha256,
    policy_sha256: candidate.policy_sha256, publication_commit_sha: receipt.commit_sha } };
