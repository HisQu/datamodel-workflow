import { DocumentRef } from "../types/documentRef";
export type { DocumentRef } from "../types/documentRef";

export type ThreadStatus = "queued" | "running" | "needs_review" | "needs_input" | "failed" | "accepted" | "discarded" | "cancelled";

export interface Thread {
  _id: string;
  owner_id?: string;
  task: "annotation" | "datamodel";
  branch: string;
  documents: DocumentRef[];
  status: ThreadStatus;
  revision: number;
  current_draft: { item_id: string; revision: number } | null;
  intent_preview?: string;
  message_preview?: string;
  created_at: string;
  updated_at: string;
  retry_at?: string | null;
  last_error?: string | null;
  accepted_revision?: number;
  continuation_source?: { thread_id: string; revision: number };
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

export interface DatamodelDraft {
  kind: "datamodel";
  schema_version: number;
  status?: string;
  report?: { valid?: boolean; issues?: Array<{ code?: string; location?: string; message: string }> };
  stages?: Array<{
    stage_id: string;
    source_id?: string | null;
    proposal_kind?: string;
    proposal?: {
      summary?: string;
      questions?: Array<{ id: string; question: string; rationale?: string; scope?: string }>;
      unresolved?: string[];
      tbox?: string;
      abox?: string;
      shapes?: string;
      queries?: Array<{ question_id: string; query: string }>;
      evidence?: Array<{ source_id: string; segment_id: string; quote: string; basis: string; rationale?: string }>;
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

export interface ThreadItem {
  item_id: string;
  sequence: number;
  type: "user_message" | "attempt" | "draft" | "status" | string;
  created_at: string;
  body: {
    text?: string;
    attempt_id?: string;
    content?: {
      draft?: AnnotationDraft;
      report?: { valid: boolean; issues: Array<{ code: string; location: string; message: string }> };
      kind?: "datamodel";
      schema_version?: number;
      stages?: DatamodelDraft["stages"];
      assistant_messages?: DatamodelDraft["assistant_messages"];
      cq_changes?: DatamodelDraft["cq_changes"];
      status?: string;
      [key: string]: unknown;
    };
    prepared?: {
      document?: DocumentRef;
      inputs?: { sources?: Array<{ source_id: string; document: DocumentRef }> };
      header?: { text: string };
      subentries?: Array<{ text: string }>;
      allowed_labels?: string[];
    };
    [key: string]: unknown;
  };
}

export function hasCurrentModelReview(thread: Thread, items: readonly ThreadItem[]): boolean {
  return Boolean(thread.task === "datamodel" && thread.current_draft && items.some(item =>
    item.type === "model_review" && item.body.draft_item_id === thread.current_draft?.item_id &&
    item.body.draft_revision === thread.current_draft?.revision));
}

export function sourceDocumentsForDraft(draft: ThreadItem, attemptsById: ReadonlyMap<string, ThreadItem>): Record<string, string> {
  const attempt = draft.body.attempt_id ? attemptsById.get(draft.body.attempt_id) : undefined;
  return Object.fromEntries((attempt?.body.prepared?.inputs?.sources ?? [])
    .map(source => [source.source_id, source.document.document_id]));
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
  publication_ready?: boolean;
  publication_reason?: string;
  stages: { intent: boolean; annotation: boolean; datamodel?: boolean };
}

export interface AcceptanceReceipt {
  operation_id: string;
  accepted_revision: number;
  scope: { project_id: string; branch: string; task: string; snapshot_sha256: string; document: DocumentRef };
}

export interface ThreadBatch {
  batch_id: string;
  branch: string;
  task: "annotation";
  scheduling_state: "pending" | "complete" | "complete_with_errors";
  created_at: string;
  total: number;
  scheduled: number;
  finished: number;
  items: Array<{ document_id: string; thread_id: string; scheduled: boolean; scheduling_error: boolean;
    status: ThreadStatus | "scheduling";
    draft_item_id: string | null; last_error: string | null }>;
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
