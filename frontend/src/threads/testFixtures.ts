/** Complete public wire fixtures for thread UI contract tests. */
import type { components } from "./api.generated";
import type { DatamodelDraft, ExtractionDraft, Thread } from "./types";

type Wire = components["schemas"];
export const fixtureHash = "a".repeat(64);
export const fixtureDocument: Wire["DocumentRef"] = {
  project_id: "rg", corpus_id: "rg", document_id: "source", revision: "v1", text_sha256: fixtureHash,
};
export const fixturePromptSource: Wire["PromptSource"] = {
  repository: "HisQu/Recipes", path: "prompts/default.yaml", commit_sha: "b".repeat(40), scope: "default",
};
export function threadFixture(value: Partial<Thread> = {}): Thread {
  return { _id: "thread", owner_id: "owner", project_id: "rg", branch: "main", task: "datamodel",
    documents: [fixtureDocument], lane: "interactive", status: "needs_review", revision: 1,
    current_attempt_id: null, current_draft: null,
    created_at: "2026-09-30T00:00:00Z", updated_at: "2026-09-30T00:00:00Z", ...value };
}
export function modellingOutput(value: Partial<DatamodelDraft> = {}): DatamodelDraft {
  return { kind: "datamodel", schema_version: 1, status: "proposed", input_sha256: fixtureHash,
    prompt_sha256: fixtureHash, report: { valid: true, issues: [] }, stages: [], assistant_messages: [], ...value };
}
export function extractionOutput(value: Partial<ExtractionDraft> = {}): ExtractionDraft {
  return { kind: "extraction", schema_version: 1, status: "proposed", candidate_sha256: fixtureHash,
    run_input_sha256: fixtureHash, checker_report: null, interpretation_present: false, proposal: null,
    report: { valid: true, issues: [] }, turns: [], unassessed_cqs: [], ...value };
}
export function annotationOutput(value: Partial<Wire["AnnotationOutputView"]> = {}): Wire["AnnotationOutputView"] {
  return { draft: { header: [], subentries: [] }, report: { valid: true, issues: [] }, section_spans: [], ...value };
}
export function modellingStage(value: Partial<Wire["StageView"]> = {}): Wire["StageView"] {
  return { stage_id: "stage", source_id: null, proposal_kind: null, proposal: null, candidate: null,
    report: { valid: true, issues: [] }, rounds: [], transcript: [], usage_by_call: [], ...value };
}
export function modelProposal(value: Partial<Wire["ModelProposal"]> = {}): Wire["ModelProposal"] {
  return { summary: "Proposed model", tbox: "", abox: "", shapes: "", ...value };
}
export function planProposal(value: Partial<Wire["PlanProposal"]> = {}): Wire["PlanProposal"] {
  return { summary: "Proposed plan", questions: [], unresolved: [], ...value };
}
export function assertionEvidence(value: Partial<Wire["AssertionEvidence"]> = {}): Wire["AssertionEvidence"] {
  return { source_id: "source", segment_id: "header", start: 0, end: 5, quote: "Alice", basis: "explicit",
    subject_iri: "urn:alice", predicate_iri: "urn:name", object: { kind: "literal", value: "Alice" }, ...value };
}
export function assistantSummary(value: Partial<Wire["AssistantSummary"]>): Wire["AssistantSummary"] {
  return { stage_id: "stage", source_id: null, provider: "test", model: "test", text: "Summary",
    text_origin: "proposal_summary", ...value };
}
export function durableCandidate(value: Partial<Wire["DurableCandidate"]>): Wire["DurableCandidate"] {
  return { modules: [], shape_modules: [], shapes: null, tbox_patch: null, shape_patch: null,
    contract_report: null, evidence_coverage_assessed: false, warnings: [], ...value };
}
export function continuationPreview(value: Partial<Wire["ContinuationPreview"]> = {}): Wire["ContinuationPreview"] {
  return { schema_version: 1, original_intent: { item_id: "intent", thread_id: "thread", text: "Research intent" },
    active_corrections: [], pending_notes: [], questions: [], current_draft: null, source_refs: [], unresolved: [], ...value };
}
const metadata = { _id: "item", item_id: "item", thread_id: "thread", sequence: 1, created_at: "2026-09-30T00:00:00Z" };

export function draftItem(value: Partial<Omit<Wire["PublicDraftItem"], "body">> & { body?: Partial<Wire["DraftView"]> } = {}): Wire["PublicDraftItem"] {
  return { ...metadata, type: "draft", ...value, body: { ...{ attempt_id: "attempt", revision: 1, content: annotationOutput() }, ...value.body } };
}

export function attemptItem(value: Partial<Omit<Wire["PublicAttemptItem"], "body">> & { body?: Partial<Wire["AttemptView"]> } = {}): Wire["PublicAttemptItem"] {
  return { ...metadata, type: "attempt", ...value, body: { ...{ attempt_id: "attempt", documents: [fixtureDocument], intent_item_ids: [], kind: "datamodel", snapshot: { commit_sha: "b".repeat(40), closure_sha256: fixtureHash } }, ...value.body } };
}

export function modelReviewItem(value: Partial<Omit<Wire["PublicModelReviewItem"], "body">> & { body?: Partial<Wire["ModelReviewView"]> } = {}): Wire["PublicModelReviewItem"] {
  return { ...metadata, type: "model_review", ...value, body: { ...{ draft_item_id: "draft", draft_revision: 1, decision: "reviewed", input_sha256: fixtureHash, output_sha256: fixtureHash, prompt_sha256: fixtureHash, reviewer_id: "reviewer" }, ...value.body } };
}

export function cqReviewItem(value: Partial<Omit<Wire["PublicCQReviewItem"], "body">> & { body?: Partial<Wire["CQReviewView"]> } = {}): Wire["PublicCQReviewItem"] {
  return { ...metadata, type: "cq_review", ...value, body: { ...{ draft_item_id: "draft", draft_revision: 1, decision: "reviewed", input_sha256: fixtureHash, output_sha256: fixtureHash, prompt_sha256: fixtureHash, reviewer_id: "reviewer" }, ...value.body } };
}

export function artifactReviewItem(value: Partial<Omit<Wire["PublicArtifactReviewItem"], "body">> & { body?: Partial<Wire["ArtifactReviewView"]> } = {}): Wire["PublicArtifactReviewItem"] {
  return { ...metadata, type: "artifact_review", ...value, body: { ...{ draft_item_id: "draft", draft_revision: 1, decision: "reviewed", artifact_kind: "tbox", input_sha256: fixtureHash, output_sha256: fixtureHash, prompt_sha256: fixtureHash, reviewer_id: "reviewer" }, ...value.body } };
}

export function extractionReviewItem(value: Partial<Omit<Wire["PublicExtractionReviewItem"], "body">> & { body?: Partial<Wire["ExtractionReviewView"]> } = {}): Wire["PublicExtractionReviewItem"] {
  return { ...metadata, type: "extraction_review", ...value, body: { ...{ draft_item_id: "draft", draft_revision: 1, decision: "reviewed", authority: "draft", release_authorized: false, candidate_sha256: fixtureHash, run_input_sha256: fixtureHash, reviewer_id: "reviewer" }, ...value.body } };
}

export function userMessageItem(value: Partial<Omit<Wire["PublicUserMessageItem"], "body">> & { body?: Partial<Wire["UserMessageView"]> } = {}): Wire["PublicUserMessageItem"] {
  return { ...metadata, type: "user_message", ...value, body: { ...{ text: "Research intent" }, ...value.body } };
}

export function statusItem(value: Partial<Omit<Wire["PublicStatusItem"], "body">> & { body?: Partial<Wire["StatusView"]> } = {}): Wire["PublicStatusItem"] {
  return { ...metadata, type: "status", ...value, body: { ...{ from: "running", to: "needs_review", reason: "Draft saved" }, ...value.body } };
}

export function cqDecisionItem(value: Partial<Omit<Wire["PublicCQDecisionItem"], "body">> & { body?: Partial<Wire["CQDecisionView"]> } = {}): Wire["PublicCQDecisionItem"] {
  return { ...metadata, type: "cq_decision", ...value, body: { ...{ actor_id: "reviewer", links: [], request: { operation_id: "decision", action: "author", reason: "Reviewed source", source_selections: [] }, result: { questions: [], unresolved: [] }, result_sha256: fixtureHash, sources: [] }, ...value.body } };
}

export function carryForwardItem(value: Partial<Omit<Wire["PublicCarryForwardItem"], "body">> & { body?: Partial<Wire["CarryForwardView"]> } = {}): Wire["PublicCarryForwardItem"] {
  return { ...metadata, type: "carry_forward", ...value, body: { ...{ source_thread_id: "source-thread", source_revision: 1, context: continuationPreview() }, ...value.body } };
}

export function stageReviewItem(value: Partial<Omit<Wire["PublicStageReviewItem"], "body">> & { body?: Partial<Wire["StageReviewView"]> } = {}): Wire["PublicStageReviewItem"] {
  return { ...metadata, type: "stage_review", ...value, body: { ...{ reviewer_id: "reviewer", request: { attempt_id: "attempt", stage_id: "stage", checkpoint_item_id: "checkpoint", checkpoint_sha256: fixtureHash, expected_revision: 1, decision: "continue", reason: null } }, ...value.body } };
}

export function tboxProposal(value: Partial<Wire["TBoxProposal"]>): Wire["TBoxProposal"] {
  return { summary: "Proposed TBox", tbox: "", ...value };
}

export function aboxProposal(value: Partial<Wire["ABoxProposal"]>): Wire["ABoxProposal"] {
  return { summary: "Proposed ABox", abox: "", ...value };
}

export function shaclProposal(value: Partial<Wire["SHACLProposal"]>): Wire["SHACLProposal"] {
  return { summary: "Proposed SHACL", shapes: "", ...value };
}

export function resolvedIntentSource(value: Partial<Wire["ResolvedIntentCQSource"]>): Wire["ResolvedIntentCQSource"] {
  return { kind: "intent", item_id: "intent", intent_sequence: 1, intent_text: "Research intent", source_sha256: fixtureHash, collection: { questions: [], unresolved: [] }, ...value };
}

export function resolvedDraftSource(value: Partial<Wire["ResolvedDraftCQSource"]>): Wire["ResolvedDraftCQSource"] {
  return { kind: "draft", item_id: "draft", revision: 1, stage_id: "cqs", proposal_kind: "cq", attempt_item_id: "attempt", input_sha256: fixtureHash, prompt_sha256: fixtureHash, source_sha256: fixtureHash, collection: { questions: [], unresolved: [] }, ...value };
}

export function preparedInputs(value: Partial<Wire["ModellingInputsDisplay"]>): Wire["ModellingInputsDisplay"] {
  return { intent: "Research intent", sources: [], ...value };
}
export function stageCheckpoint(value: Partial<Wire["CheckpointView"]> = {}): Wire["CheckpointView"] {
  return { schema_version: 1, run_id: "attempt", input_sha256: fixtureHash, prompt_sha256: fixtureHash,
    prompt_source_sha256: fixtureHash, ordinal: 1, stage: modellingStage(), bound_inputs_sha256: fixtureHash,
    rendered_messages_sha256: fixtureHash, calls_used: 1, estimated_tokens_used: 50,
    checkpoint_sha256: fixtureHash, ...value };
}
export function stageCheckpointItem(value: Partial<Omit<Wire["PublicStageCheckpointItem"], "body">> &
  { body?: Wire["CheckpointView"] } = {}): Wire["PublicStageCheckpointItem"] {
  return { ...metadata, type: "stage_checkpoint", ...value, body: value.body ?? stageCheckpoint() };
}
export function resolvedArtifactSource(value: Partial<Wire["ResolvedArtifactCQSource"]>): Wire["ResolvedArtifactCQSource"] {
  return { kind: "saved_artifact", selector: { thread_id: "producer", item_id: "saved", stage_id: "cqs", sha256: fixtureHash },
    origin: { thread_id: "producer", item_id: "saved", stage_id: "cqs", sha256: fixtureHash, attempt_id: "attempt" },
    proposal_kind: "cqs", input_sha256: fixtureHash, prompt_sha256: fixtureHash,
    source_sha256: fixtureHash, collection: { questions: [], unresolved: [] }, ...value };
}
export function extractionException(value: Partial<Wire["ExtractionExceptionContext"]>): Wire["ExtractionExceptionContext"] {
  return { attempt_id: "attempt", authority: "draft", candidate_sha256: fixtureHash,
    draft_item_id: "draft", draft_revision: 1, evidence: assertionEvidence(), evidence_index: 0,
    model_draft: null, observed_report: { valid: false, checker: null, checker_report_sha256: null,
      issue_counts: {}, issue_details: "saved extraction draft item", unassessed_cqs: [] },
    reason: "Question about source evidence", release_authorized: false, run_input_sha256: fixtureHash,
    source: fixtureDocument, source_revision: 1, source_thread_id: "source-thread", ...value };
}
export function checkerReport(value: Partial<Wire["datamodel_workflow__validation__models__ValidationReport"]> = {}): Wire["datamodel_workflow__validation__models__ValidationReport"] {
  const skipped = { status: "skipped" as const, detail: "Not applicable" };
  return { report_sha256: fixtureHash, input_hashes: {}, syntax: skipped, vocabulary: skipped,
    shape_syntax: skipped, shacl: skipped, catalogue: skipped, robot: skipped, cqs: [], ...value };
}
export function verificationArtifact(value: Partial<Wire["VerificationArtifact"]> = {}): Wire["VerificationArtifact"] {
  return { scope: "abox_against_selected_tbox_shacl", status: "passed",
    current_cq_comparison_status: "unassessed", candidate_tree_sha256: fixtureHash,
    tbox: { producer_id: "tbox", kind: "tbox", sha256: fixtureHash },
    abox: { producer_id: "abox", kind: "abox", sha256: fixtureHash },
    shacl: { producer_id: "shacl", kind: "shacl", sha256: fixtureHash }, contract_report: checkerReport(), ...value };
}

export function cqRequest(value: Partial<Wire["CQDecisionRequest"]>): Wire["CQDecisionRequest"] {
  return { operation_id: "decision", action: "author", reason: "Reviewed question", source_selections: [], ...value };
}
export function cqQuestion(value: Partial<Wire["ProposedQuestion"]>): Wire["ProposedQuestion"] {
  return { id: "q1", question: "Who petitioned?", rationale: "Question about the source", scope: "document", ...value };
}
