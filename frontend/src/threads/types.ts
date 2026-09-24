export type ThreadStatus = "queued" | "running" | "needs_review" | "needs_input" | "failed" | "accepted" | "discarded" | "cancelled";

export interface DocumentRef {
  project_id: string;
  corpus_id: string;
  document_id: string;
  revision: string;
  text_sha256: string;
}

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
  stages: { intent: boolean; annotation: boolean; datamodel?: boolean };
}

export interface AcceptanceReceipt {
  operation_id: string;
  accepted_revision: number;
  scope: { project_id: string; branch: string; task: string; snapshot_sha256: string; document: DocumentRef };
}
