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

export interface ThreadItem {
  item_id: string;
  sequence: number;
  type: "user_message" | "attempt" | "draft" | "status" | string;
  created_at: string;
  body: {
    text?: string;
    content?: {
      draft?: AnnotationDraft;
      report?: { valid: boolean; issues: Array<{ code: string; location: string; message: string }> };
    };
    prepared?: {
      document?: DocumentRef;
      header?: { text: string };
      subentries?: Array<{ text: string }>;
      allowed_labels?: string[];
    };
    [key: string]: unknown;
  };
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
  stages: { intent: boolean; annotation: boolean };
  datamodel_generation_ready?: boolean;
}

export interface AcceptanceReceipt {
  operation_id: string;
  accepted_revision: number;
  scope: { project_id: string; branch: string; task: string; snapshot_sha256: string; document: DocumentRef };
}
