import { DocumentRef } from "../types/documentRef";
import { discoveredSourceDocuments } from "./search";
export type { DocumentRef } from "../types/documentRef";

export type ThreadStatus = "queued" | "running" | "needs_review" | "needs_input" | "failed" | "accepted" | "discarded" | "cancelled";
export type ThreadTask = "annotation" | "datamodel" | "extraction";
export interface ModelDraftRef { model_thread_id: string; draft_item_id: string; draft_revision: number }

export interface Thread {
  _id: string;
  owner_id?: string;
  task: ThreadTask;
  branch: string;
  project_id?: string;
  documents: DocumentRef[];
  status: ThreadStatus;
  revision: number;
  current_draft: { item_id: string; revision: number } | null;
  pending_stage_review?: StageReviewGate | null;
  model_draft?: ModelDraftRef | null;
  intent_preview?: string;
  message_preview?: string;
  created_at: string;
  updated_at: string;
  retry_at?: string | null;
  last_error?: string | null;
  accepted_revision?: number;
  continuation_source?: { thread_id: string; revision: number };
}

export interface StageReviewGate {
  attempt_id: string;
  stage_id: string;
  checkpoint_item_id: string;
  checkpoint_sha256: string;
}

export interface StageCheckpoint {
  schema_version: number;
  run_id: string;
  input_sha256: string;
  prompt_sha256: string;
  prompt_source_sha256: string;
  ordinal: number;
  previous_checkpoint_sha256?: string | null;
  stage: { stage_id: string; source_id?: string | null; proposal_kind?: string | null;
    proposal?: unknown; report?: DraftReport; candidate?: unknown; transcript?: unknown[] };
  bound_inputs_sha256: string;
  rendered_messages_sha256: string;
  calls_used: number;
  estimated_tokens_used: number;
  checkpoint_sha256: string;
}

export interface StageReviewDetail {
  gate: StageReviewGate;
  bound_inputs: Array<{ port: string; producer_id: string; kind: string; sha256: string; proposal: unknown }>;
  source_refs: Array<{ source_id: string; document: DocumentRef }>;
  annotation_sources: Array<{ source_id: string; header: { text: string; start: number; end: number };
    subentries: Array<{ text: string; start: number; end: number }>; allowed_labels: string[] }>;
  stage_leaves: StageCheckpoint[];
}

export interface StageReviewRequest extends StageReviewGate {
  expected_revision: number;
  operation_id: string;
  decision: "continue" | "changes_requested";
  reason?: string;
}

export interface AnnotationEntity {
  type: string;
  value: string;
  start?: number;
  end?: number;
}

export interface AnnotationDraft {
  header: AnnotationEntity[];
  subentries: AnnotationEntity[][];
}

export type ArtifactKind = "tbox" | "abox" | "shacl";
export type ReportKind = "verification" | "assessment";
export type ReviewArtifactKind = ArtifactKind | ReportKind;

export interface DatamodelDraft {
  kind: "datamodel" | "cqs" | ReviewArtifactKind;
  schema_version: number;
  status?: string;
  selected_plan_stage_id?: string | null;
  selected_model_stage_id?: string | null;
  selected_cq_stage_id?: string | null;
  selected_artifact_stage_id?: string | null;
  report?: DraftReport;
  stages?: Array<{
    stage_id: string;
    transcript?: unknown[];
    source_id?: string | null;
    proposal_kind?: string;
    report?: DraftReport;
    proposal?: {
      summary?: string;
      questions?: Array<{ id: string; question: string; rationale?: string; scope?: string }>;
      unresolved?: string[];
      tbox?: string;
      tbox_removals_nt?: string;
      abox?: string;
      shapes?: string;
      shape_removals_nt?: string;
      queries?: Array<{ question_id: string; query: string }>;
      evidence?: SourceEvidence[];
      [key: string]: unknown;
    };
    candidate?: {
      modules?: Array<{ path: string; content: string }>;
      shape_modules?: Array<{ path: string; content: string }>;
      shapes?: { path: string; content: string } | null;
      tbox_patch?: { additions_nt: string; removals_nt: string };
      shape_patch?: { additions_nt: string; removals_nt: string };
      contract_report?: unknown;
      warnings?: string[];
      evidence_coverage_assessed?: boolean;
    } | null;
  }>;
  assistant_messages?: Array<{ stage_id: string; source_id?: string | null; text: string; text_origin?: string; provider?: string; model?: string; truncated?: boolean }>;
  cq_changes?: Array<{ kind: "added" | "revised" | "dropped"; question_id: string;
    previous?: { question: string } | null; current?: { question: string } | null;
    rationale?: string | null; rationale_source?: string }>;
  [key: string]: unknown;
}

export interface ModelRdfCorrection { tbox: string; abox: string; shapes: string }
export interface HumanModelEdit {
  parent_draft_item_id: string;
  parent_draft_revision: number;
  parent_output_sha256: string;
  editor_id: string;
  evidence_documents: DocumentRef[];
  changed_fields: Array<keyof ModelRdfCorrection>;
}

export interface CQQuestion { id: string; question: string; rationale?: string; scope?: string }
export interface CQProposal { questions: CQQuestion[]; unresolved: string[] }
export interface SelectedCQBinding { thread_id: string; decision_item_id: string; result_sha256: string;
  proposal: CQProposal }
export interface SelectedCQPreview { thread_id: string; decision_item_id: string; result_sha256: string;
  questions: CQQuestion[]; unresolved: string[] }
export interface SelectedAnnotationRef { source_id: string; document: DocumentRef; snapshot_sha256: string;
  accepted_revision: number; content_sha256: string }
export interface SavedArtifactSelector { thread_id: string; item_id: string; stage_id: string; sha256: string }
export interface SavedArtifactCandidate {
  selector: SavedArtifactSelector; kind: string; source_type: "draft" | "stage_checkpoint";
  created_at?: string; draft_revision?: number; summary: string;
}
export interface SelectedArtifactInput { alias: string; kind: string; origin: SavedArtifactSelector & {
  attempt_id?: string; created_at?: string; draft_revision?: number } }
export type CQDecisionAction = "author" | "keep" | "reword" | "merge" | "split" | "defer" | "retire";
export type CQDecisionSource =
  | { kind: "intent"; item_id: string }
  | { kind: "draft"; item_id: string; revision: number; stage_id: string }
  | { kind: "decision"; item_id: string }
  | { kind: "thread_decision"; thread_id: string; item_id: string }
  | { kind: "catalogue"; closure_sha256: string; module_id: string; cq_id: string };
export interface CQCatalogueQuestion {
  cq_id: string;
  module_id: string;
  question: string;
  origin: string;
  revision: string;
  scope: "document" | "segment" | "corpus";
  query: string | null;
  ordered: boolean;
  expected: { reviewed_revision: string; ask: boolean | null;
    rows: Array<Record<string, RdfTerm>> | null } | null;
  not_applicable_reason: string | null;
  applicability_review_revision: string | null;
  source_commit_sha: string | null;
  reviewed_revision: string | null;
}
export interface CQCatalogueMenu {
  closure_sha256: string;
  modules: Array<{ module_id: string;
    source: { repository: string; commit_sha: string; path: string; sha256: string; blob_sha: string };
    questions: Array<{ source: Extract<CQDecisionSource, { kind: "catalogue" }>;
      proposal: CQQuestion; catalogue_question: CQCatalogueQuestion }> }>;
}
export interface CQSourceSelection { source: CQDecisionSource; source_question_ids: string[] }
export interface CQDecisionRequest {
  operation_id: string;
  expected_revision: number;
  source_selections: CQSourceSelection[];
  action: CQDecisionAction;
  results: CQQuestion[];
  reason: string;
}
export type SavedCQDecisionRequest = Omit<CQDecisionRequest, "expected_revision"> |
  { operation_id: string; source: CQDecisionSource; source_question_ids: string[];
    action: CQDecisionAction; results: CQQuestion[]; reason: string };
export type CQResolvedSource = CQDecisionSource & { collection: CQProposal; source_sha256: string;
  source_decision_sha256?: string;
  catalogue_source?: CQCatalogueMenu["modules"][number]["source"];
  catalogue_question?: CQCatalogueQuestion;
  [key: string]: unknown };
export interface CQDecisionLink { source_selection_index?: number; source_question_id: string;
  result_question_id: string }
export interface CQDecisionBody {
  request: SavedCQDecisionRequest;
  sources?: CQResolvedSource[];
  source?: CQResolvedSource;
  result: CQProposal;
  result_sha256: string;
  links: CQDecisionLink[];
  actor_id: string;
}

export interface DraftReport {
  valid: boolean;
  issues: Array<{ code?: string; location?: string; message: string }>;
}

export interface ArtifactRef { producer_id: string; kind: string; sha256: string }
export type VerificationStatus = "passed" | "failed" | "unassessed";
export type CheckSectionStatus = "passed" | "failed" | "skipped" | "unavailable";
export interface CheckSection { status: CheckSectionStatus; detail: string; issues?: string[] }
export interface VerificationReport {
  report_sha256?: string;
  syntax?: CheckSection;
  vocabulary?: CheckSection;
  shape_syntax?: CheckSection;
  shacl?: CheckSection;
  catalogue?: CheckSection;
  robot?: CheckSection;
  cqs?: Array<{ cq_id: string; execution: CheckSection; comparison: CheckSection }>;
  regressions?: Array<{ fixture_id: string; shacl: CheckSection;
    cqs: Array<{ cq_id: string; execution: CheckSection; comparison: CheckSection }> }>;
  [key: string]: unknown;
}
export interface VerificationArtifact {
  scope: string;
  status: VerificationStatus;
  current_cq_comparison_status: "unassessed";
  tbox: ArtifactRef;
  abox: ArtifactRef;
  shacl: ArtifactRef;
  candidate_tree_sha256: string;
  contract_report: VerificationReport;
}
export interface AssessmentCitation { input: "artifact" | "verification"; pointer: string; quote: string }
export interface AssessmentFinding {
  severity: "info" | "concern" | "critical";
  observation: string;
  rationale: string;
  recommendation?: string | null;
  citations: AssessmentCitation[];
}
export interface AssessedArtifact {
  target: ArtifactRef;
  verification?: ArtifactRef | null;
  assessment: { summary: string; findings: AssessmentFinding[] };
}

export interface SourceEvidence {
  source_id: string;
  segment_id: string;
  quote: string;
  basis: "explicit" | "interpretation" | "unresolved";
  rationale?: string | null;
}

export interface ExtractionDraft {
  kind: "extraction";
  schema_version: 1;
  status: "proposed" | "needs_review";
  candidate_sha256: string;
  run_input_sha256: string;
  proposal: { summary: string; abox: string; evidence: Array<SourceEvidence & {
    subject_iri: string; predicate_iri: string; object: { kind: string; value: string; datatype?: string | null; language?: string | null };
    start: number; end: number;
  }> } | null;
  report: DraftReport;
  checker_report: Record<string, unknown> | null;
  unassessed_cqs: string[];
  interpretation_present: boolean;
}

export interface ExtractionCandidate {
  ready: boolean;
  authority: "draft";
  release_authorized: false;
  candidate_sha256: string;
  snapshot_sha256: string;
  prompt_sha256: string;
  document_scope: "document";
  has_shapes: boolean;
  cq_count: number;
  reason?: string;
  model_draft?: ModelDraftRef | null;
}

export interface ExtractionPilot {
  pilot_id: string;
  thread_id: string;
  candidate_sha256: string;
  created_at: string;
  authority: "draft";
  release_authorized: false;
  model_draft?: ModelDraftRef | null;
  total: number;
  counts: Record<string, number>;
  unassessed_cq_count: number;
  members: Array<{
    source: DocumentRef;
    status: string;
    thread_id?: string;
    attempt_id?: string;
    draft_item_id?: string;
    draft_revision?: number;
    review_item_id?: string;
    technical_valid?: boolean;
    unassessed_cqs?: string[];
  }>;
}

export type ExtractionPilotSummary = Pick<ExtractionPilot, "pilot_id" | "thread_id" | "candidate_sha256" | "created_at">;
export interface ExtractionPilotPage { items: ExtractionPilotSummary[]; next_after: string | null }

export interface AnnotationDraftContent {
  kind?: undefined;
  draft?: AnnotationDraft;
  report?: DraftReport;
}

export type ThreadDraftContent = AnnotationDraftContent | DatamodelDraft | ExtractionDraft;

export function isArtifactKind(kind: unknown): kind is ArtifactKind {
  return kind === "tbox" || kind === "abox" || kind === "shacl";
}

export function isReviewArtifactKind(kind: unknown): kind is ReviewArtifactKind {
  return isArtifactKind(kind) || kind === "verification" || kind === "assessment";
}

export function isArtifactDraft(content: ThreadDraftContent | undefined): content is DatamodelDraft & { kind: ArtifactKind } {
  return isArtifactKind(content?.kind);
}

export function selectedArtifactStage(content: DatamodelDraft) {
  return isArtifactKind(content.kind) ? content.stages?.find(item =>
    item.stage_id === content.selected_artifact_stage_id && item.proposal_kind === content.kind) : undefined;
}

export function selectedModelStage(content: DatamodelDraft) {
  return content.selected_model_stage_id
    ? content.stages?.find(stage => stage.stage_id === content.selected_model_stage_id &&
      stage.proposal_kind === "model")
    : [...(content.stages ?? [])].reverse().find(stage => stage.proposal_kind === "model");
}

export function isReportDraft(content: ThreadDraftContent | undefined): content is DatamodelDraft & { kind: ReportKind } {
  return content?.kind === "verification" || content?.kind === "assessment";
}

export function selectedReportStage(content: DatamodelDraft) {
  return isReportDraft(content) ? content.stages?.find(item =>
    item.stage_id === content.selected_artifact_stage_id && item.proposal_kind === content.kind) : undefined;
}

export interface ThreadItem {
  item_id: string;
  sequence: number;
  type: "user_message" | "attempt" | "draft" | "status" | string;
  created_at: string;
  body: {
    text?: string;
    attempt_id?: string;
    human_model_edit?: HumanModelEdit;
    content?: ThreadDraftContent;
    prepared?: {
      document?: DocumentRef;
      inputs?: { intent?: string; sources?: Array<{ source_id: string; document: DocumentRef }>;
        selected_cqs?: SelectedCQBinding | null; selected_annotations?: SelectedAnnotationRef[];
        selected_artifacts?: SelectedArtifactInput[] };
      source?: { source_id: string; document: DocumentRef };
      header?: { text: string };
      subentries?: Array<{ text: string }>;
      snapshot?: { commit_sha: string; closure_sha256: string };
      allowed_labels?: string[];
    };
    [key: string]: unknown;
  };
}

export type DraftReviewKind = "model_review" | "cq_review" | "artifact_review" | "extraction_review";
export type DraftReviewDecision = "reviewed" | "changes_requested";

export function currentDraftReview(thread: Thread, items: readonly ThreadItem[],
  reviewKind: DraftReviewKind, artifactKind?: ReviewArtifactKind, artifactStageId?: string | null): ThreadItem | undefined {
  const task = reviewKind === "extraction_review" ? "extraction" : "datamodel";
  if (thread.task !== task || !thread.current_draft ||
      (reviewKind === "artifact_review" && (!artifactKind || !artifactStageId))) return undefined;
  return items.find(item =>
    item.type === reviewKind && item.body.draft_item_id === thread.current_draft?.item_id &&
    item.body.draft_revision === thread.current_draft?.revision &&
    (reviewKind !== "artifact_review" || (item.body.artifact_kind === artifactKind &&
      item.body.artifact_stage_id === artifactStageId)));
}

export function hasCurrentDraftReview(thread: Thread, items: readonly ThreadItem[],
  reviewKind: DraftReviewKind, artifactKind?: ReviewArtifactKind, artifactStageId?: string | null): boolean {
  return Boolean(currentDraftReview(thread, items, reviewKind, artifactKind, artifactStageId));
}

export function draftReviewDecision(item: ThreadItem | undefined): DraftReviewDecision | undefined {
  return item?.body.decision === "reviewed" || item?.body.decision === "changes_requested" ?
    item.body.decision : undefined;
}

export function preparedSourceDocumentsForDraft(draft: ThreadItem,
  attemptsById: ReadonlyMap<string, ThreadItem>): Record<string, string> {
  const attempt = draft.body.attempt_id ? attemptsById.get(draft.body.attempt_id) : undefined;
  const prepared = attempt?.body.prepared;
  const sources = prepared?.source ? [prepared.source] : prepared?.inputs?.sources ?? [];
  return Object.fromEntries(sources
    .map(source => [source.source_id, source.document.document_id]));
}

export function sourceDocumentsForDraft(draft: ThreadItem, attemptsById: ReadonlyMap<string, ThreadItem>): Record<string, string> {
  const content = draft.body.content;
  const stages = content && "stages" in content ? content.stages ?? [] : [];
  return { ...discoveredSourceDocuments(stages.map(stage => stage.transcript)),
    ...preparedSourceDocumentsForDraft(draft, attemptsById) };
}

export interface ThreadEvents {
  thread: Thread;
  items: ThreadItem[];
  next_sequence: number;
}

export interface ThreadCapabilities {
  can_save_intent: boolean;
  annotation_ready: boolean;
  reasons: string[];
  datamodel_generation_ready?: boolean;
  datamodel_reasons?: string[];
  max_batch_documents: number;
  extraction_ready?: boolean;
  extraction_reasons?: string[];
  saved_extraction_ready?: boolean;
  saved_extraction_reasons?: string[];
  publication_ready?: boolean;
  publication_reason?: string;
  stages: { intent: boolean; annotation: boolean; datamodel?: boolean; extraction?: boolean };
  context_options?: { knowledge_modes: Array<"full" | "ranked">; max_example_count: number;
    default_example_count: number | null; interpretation_allowed: boolean; default_knowledge_mode: "full" | "ranked";
    default_interpretation_allowed: boolean; schema_term_modes?: Array<"extend_owned" | "existing_only">;
    default_schema_term_mode?: "extend_owned" | "existing_only" };
}

export interface WorkflowContextChoice {
  knowledge_mode: "full" | "ranked";
  example_count: number | null;
  interpretation_allowed: boolean | null;
  schema_term_mode?: "extend_owned" | "existing_only";
}

export interface WorkflowExampleSource {
  document: DocumentRef;
  evidence_documents?: DocumentRef[];
  accepted: { revision: number; thread_id: string; attempt_id: string; draft_item_id: string;
    draft_revision: number; operation_id: string } | null;
  accepted_output_sha256: string;
}

export interface WorkflowPreview {
  task: "annotation" | "datamodel";
  prepared_input_sha256: string;
  prompt: { source: Record<string, unknown>; sha256: string; set_id: string };
  selection: Record<string, unknown>;
  sources: DocumentRef[];
  reference_materials?: DocumentRef[];
  materials?: Array<{ alias: string; document: DocumentRef; source_id: string; role: "primary" | "reference" }>;
  examples: DocumentRef[];
  example_groups?: Array<{ task: "annotation" | "datamodel"; examples: DocumentRef[];
    requested_count: number | null; actual_count: number; selection_reason: string;
    selection_warnings: string[]; example_sources: WorkflowExampleSource[] }>;
  example_requested_count?: number | null;
  example_actual_count?: number;
  example_sources?: WorkflowExampleSource[];
  example_selection_warnings?: string[];
  example_selection_reason: string | null;
  context: { identity_sha256: string | null; knowledge_mode: "full" | "ranked"; interpretation_allowed: boolean | null };
  selected_cqs?: SelectedCQPreview;
  selected_annotations?: SelectedAnnotationRef[];
  selected_artifacts?: SelectedArtifactInput[];
  stages: Array<{ stage_id: string; parser: string; depends_on: string[]; inputs?: Record<string, string>;
    tools?: string[]; status: "ready" | "awaiting_output";
    messages?: Array<{ role: string; content: string }>; estimated_prompt_tokens?: number;
    estimated_request_tokens?: number; source_id?: string;
    sources?: Array<{ source_id: string; messages: Array<{ role: string; content: string }>;
      estimated_prompt_tokens: number; estimated_request_tokens?: number }> }>;
}

export interface AcceptanceReceipt {
  operation_id: string;
  accepted_revision: number;
  scope: { project_id: string; branch: string; task: string; snapshot_sha256: string; document: DocumentRef };
}

export interface ThreadBatch {
  batch_id: string;
  branch: string;
  task: "annotation" | "extraction" | "datamodel";
  authority?: "draft";
  release_authorized?: false;
  model_draft?: ModelDraftRef;
  candidate_sha256?: string;
  created_at: string;
  total: number;
  finished: number;
  items: Array<{ document_id: string; thread_id: string;
    status: ThreadStatus;
    draft_item_id: string | null; last_error: string | null;
    pending_stage_review?: StageReviewGate | null }>;
}

export interface DatamodelBatchPreview {
  task: "datamodel";
  prepared_input_sha256: string;
  items: Array<{ document_id: string; preview: WorkflowPreview }>;
}

export interface ContinuationPreview {
  schema_version: number;
  original_intent: { thread_id: string; item_id: string; text: string };
  active_corrections: Array<{ thread_id: string; item_id: string; text: string }>;
  pending_notes: Array<{ thread_id: string; item_id: string; text: string }>;
  current_draft: { thread_id: string; item_id: string; revision: number; review: string | null } | null;
  questions: Array<{ question: { id: string; question: string }; status: string }>;
  unresolved: string[];
  source_refs: DocumentRef[];
}

export interface PublicationReadiness {
  expected_head_sha: string;
  expected_revision: number;
  draft_item_id: string | null;
  draft_revision: number | null;
  questions: Array<{ question_id: string; question: string; query: string; query_kind: "ASK" | "SELECT" | "unsupported";
    scope?: string;
    variables?: string[]; observed_rows?: Array<Record<string, RdfTerm>> }>;
  existing_questions: PublicationReadiness["questions"];
  accepted_fixture_ids: string[];
  required_fixture_question_ids: string[];
  shape_review_status: string;
  blockers: string[];
}

export interface ReviewedAsk {
  question_id: string;
  reviewed_revision: string;
  ask: boolean;
}

export interface RdfTerm { kind: "uri" | "literal" | "bnode"; value: string; datatype?: string | null; language?: string | null }

export interface ReviewedSelect {
  question_id: string;
  reviewed_revision: string;
  rows: Array<Record<string, RdfTerm>>;
}

export type ReviewedFixtureCQ = (ReviewedAsk | ReviewedSelect) & { fixture_id: string };

export interface PreparePublicationRequest {
  expected_revision: number;
  draft_item_id: string;
  draft_revision: number;
  expected_head_sha: string;
  shapes_review_revision: string;
  reviewed_cqs: Array<ReviewedAsk | ReviewedSelect>;
  current_sample_cqs: Array<ReviewedAsk | ReviewedSelect>;
  reviewed_fixture_cqs: ReviewedFixtureCQ[];
}

export interface PublicationPreparation {
  candidate_sha256: string;
  acknowledgement_sha256: string;
  expected_head_sha: string;
  source_and_output_hashes: Record<string, string>;
  owned_source_review: Record<string, string>;
  report: { valid?: boolean; checks?: Record<string, unknown>; [key: string]: unknown };
}
