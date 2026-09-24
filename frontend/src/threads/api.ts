import { ApiClient } from "../api/client";
import { ApiError } from "../utils/apiError";
import { PersonalRecipeChoice } from "./recipes";
import { AcceptanceReceipt, AnnotationDraft, ContinuationPreview, PreparePublicationRequest, PublicationPreparation, PublicationReadiness, Thread, ThreadBatch, ThreadCapabilities, ThreadEvents } from "./types";

const base = "/api/threads";
const segment = (id: string) => encodeURIComponent(id);

export function createThreadApi(api: ApiClient) {
  return {
    list: (options: { branch?: string; documentId?: string; query?: string; after?: string; limit?: number }) => {
      const params = new URLSearchParams();
      if (options.branch) params.set("branch", options.branch);
      if (options.documentId) params.set("document_id", options.documentId);
      if (options.query) params.set("q", options.query);
      if (options.after) params.set("after", options.after);
      params.set("limit", String(options.limit ?? 50));
      return api.get<Thread[]>(`${base}?${params}`);
    },
    capabilities: () => api.get<ThreadCapabilities>(`${base}/capabilities`),
    batches: (branch: string) => api.get<ThreadBatch[]>(`/api/thread-batches?branch=${encodeURIComponent(branch)}`),
    batch: (batchId: string) => api.get<ThreadBatch>(`/api/thread-batches/${segment(batchId)}`),
    retryBatchScheduling: (batchId: string) =>
      api.post<ThreadBatch>(`/api/thread-batches/${segment(batchId)}/retry-scheduling`, {}),
    startBatch: (body: { batch_id: string; branch: string; task: "annotation"; document_ids: string[];
      intent: string; selection: { provider: string; model: string } }) =>
      api.post<ThreadBatch>("/api/thread-batches", body),
    saveIntent: (body: { thread_id: string; document_ids: string[]; branch: string; intent: string; task: "annotation" | "datamodel" }) =>
      api.post<Thread>(`${base}/intents`, body),
    addNote: (id: string, body: { expected_revision: number; message_id: string; text: string }) =>
      api.post<Thread>(`${base}/${segment(id)}/messages`, body),
    generate: (id: string, body: { expected_revision: number; target_document_id: string; selection: { provider: string; model: string };
      personal_prompt?: PersonalRecipeChoice }) =>
      api.post<Thread>(`${base}/${segment(id)}/run`, body),
    generateModel: (id: string, body: { expected_revision: number; selection: { provider: string; model: string }; document_ids: string[];
      intent_item_id: string; prior_draft_item_id?: string; personal_prompt?: PersonalRecipeChoice }) =>
      api.post<Thread>(`${base}/${segment(id)}/model`, body),
    continueModel: (id: string, expected_revision: number) =>
      api.post<Thread>(`${base}/${segment(id)}/continue`, { expected_revision }),
    continuationPreview: (id: string) => api.get<ContinuationPreview>(`${base}/${segment(id)}/continuation-preview`),
    compact: (id: string, expected_revision: number, operation_id: string) =>
      api.post<Thread>(`${base}/${segment(id)}/compact`, { expected_revision, operation_id }),
    continueInNewThread: (id: string, expected_revision: number, new_thread_id: string) =>
      api.post<Thread>(`${base}/${segment(id)}/continue-in-new-thread`, { expected_revision, new_thread_id }),
    publicationReadiness: (id: string) => api.get<PublicationReadiness>(`${base}/${segment(id)}/publication/readiness`),
    preparePublication: (id: string, body: PreparePublicationRequest) =>
      api.post<PublicationPreparation>(`${base}/${segment(id)}/publication/prepare`, body),
    publishPublication: (id: string, body: { expected_revision: number; draft_item_id: string;
      draft_revision: number; expected_head_sha: string; acknowledgement_sha256: string;
      operation_id: string; version: string }) =>
      api.post<{ commit_sha: string; tag: string; candidate_sha256: string }>(`${base}/${segment(id)}/publish`, body),
    reviewModel: (id: string, body: { expected_revision: number; draft_item_id: string; draft_revision: number; decision: "reviewed" | "changes_requested" }) =>
      api.post<Thread>(`${base}/${segment(id)}/review`, body),
    replaceDocuments: (id: string, expected_revision: number, document_ids: string[], refresh_document_ids: string[] = []) =>
      api.put<Thread>(`${base}/${segment(id)}/documents`, {
        expected_revision, document_ids,
        ...(refresh_document_ids.length ? { refresh_document_ids } : {}),
      }),
    events: (id: string, afterSequence = 0) =>
      api.get<ThreadEvents>(`${base}/${segment(id)}/events?after_sequence=${afterSequence}&limit=200`),
    get: (id: string) => api.get<Thread>(`${base}/${segment(id)}`),
    edit: (id: string, expected_revision: number, draft: AnnotationDraft) =>
      api.put<Thread>(`${base}/${segment(id)}/draft`, { expected_revision, draft }),
    accept: (id: string, body: { operation_id: string; draft_item_id: string; draft_revision: number; expected_accepted_revision: number }) =>
      api.post<AcceptanceReceipt>(`${base}/${segment(id)}/accept`, body),
    retry: (id: string, expected_revision: number) =>
      api.post<Thread>(`${base}/${segment(id)}/retry`, { expected_revision }),
    changeStatus: (id: string, action: "cancel" | "reject", expected_revision: number) =>
      api.post<Thread>(`${base}/${segment(id)}/${action}`, { expected_revision }),
  };
}

export function currentThreadFromConflict(error: unknown): Thread | null {
  if (!(error instanceof ApiError) || error.status !== 409) return null;
  try {
    const body = JSON.parse(error.body);
    return body?.detail?.current ?? null;
  } catch {
    return null;
  }
}
