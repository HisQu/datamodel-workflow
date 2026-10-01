import type { components } from "./api.generated";
import { ApiClient } from "../api/client";
import { ApiError } from "../utils/apiError";
import { ContinuationPreview, DatamodelBatchPreview, PreparePublicationRequest, PublicationPreparation, PublicationReadiness, SavedArtifactCandidate, Thread, ThreadBatch, ThreadCapabilities, ThreadEvents, ThreadTask, WorkflowPreview } from "./types";

type Wire = components["schemas"];

export type AnnotationRunRequest = Wire["RunAnnotation"];
export type ModelRunRequest = Wire["RunModel"];

const base = "/api/threads";
const segment = (id: string) => encodeURIComponent(id);

export function createThreadApi(api: ApiClient) {
  return {
    list: (options: { branch?: string; task?: ThreadTask; documentId?: string; query?: string; after?: string; limit?: number }) => {
      const params = new URLSearchParams();
      if (options.branch) params.set("branch", options.branch);
      if (options.task) params.set("task", options.task);
      if (options.documentId) params.set("document_id", options.documentId);
      if (options.query) params.set("q", options.query);
      if (options.after) params.set("after", options.after);
      params.set("limit", String(options.limit ?? 50));
      return api.get<Thread[]>(`${base}?${params}`);
    },
    capabilities: () => api.get<ThreadCapabilities>(`${base}/capabilities`),
    savedArtifacts: (threadId: string, kind: string, afterSequence = 0, limit = 50) => {
      const params = new URLSearchParams({ kind, after_sequence: String(afterSequence), limit: String(limit) });
      return api.get<{ items: SavedArtifactCandidate[]; next_after_sequence: number | null }>(
        `${base}/${segment(threadId)}/saved-artifacts?${params}`);
    },
    batches: (branch: string) => api.get<ThreadBatch[]>(`/api/thread-batches?branch=${encodeURIComponent(branch)}`),
    batch: (batchId: string) => api.get<ThreadBatch>(`/api/thread-batches/${segment(batchId)}`),
    previewBatch: (body: Wire["BatchRequest"]) =>
      api.post<DatamodelBatchPreview>("/api/thread-batches/preview", body),
    startBatch: (body: Wire["StartBatch"]) =>
      api.post<ThreadBatch>("/api/thread-batches", body),
    saveIntent: (body: Wire["StartIntent"]) =>
      api.post<Thread>(`${base}/intents`, body),
    extract: (id: string, body: Wire["RunExtraction"]) =>
      api.post<Wire["DraftExtractionThreadView"]>(`${base}/${segment(id)}/extract`, body),
    reviewExtraction: (id: string, body: Wire["ReviewExtraction"]) =>
      api.post<Wire["DraftExtractionThreadView"]>(
        `${base}/${segment(id)}/extraction-review`, body),
    addNote: (id: string, body: Wire["AddMessage"]) =>
      api.post<Thread>(`${base}/${segment(id)}/messages`, body),
    generate: (id: string, body: AnnotationRunRequest) =>
      api.post<Thread>(`${base}/${segment(id)}/run`, body),
    annotationPreview: (id: string, body: AnnotationRunRequest) =>
      api.post<WorkflowPreview>(`${base}/${segment(id)}/annotation-preview`, body),
    generateModel: (id: string, body: ModelRunRequest) =>
      api.post<Thread>(`${base}/${segment(id)}/model`, body),
    modelPreview: (id: string, body: ModelRunRequest) =>
      api.post<WorkflowPreview>(`${base}/${segment(id)}/model-preview`, body),
    sendToDesign: (id: string, body: Wire["SendToDesign"]) =>
      api.post<Thread>(`${base}/${segment(id)}/send-to-design`, body),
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
    publishPublication: (id: string, body: Wire["PublishPublication"]) =>
      api.post<{ commit_sha: string; tag: string; candidate_sha256: string }>(`${base}/${segment(id)}/publish`, body),
    reviewModel: (id: string, body: Wire["ReviewModel"]) =>
      api.post<Thread>(`${base}/${segment(id)}/review`, body),
    draftProvenance: (id: string, draftItemId: string, revision: number) =>
      api.get<{ format: "nt"; sha256: string; content: string }>(
        `${base}/${segment(id)}/drafts/${segment(draftItemId)}/provenance?revision=${encodeURIComponent(String(revision))}`),
    replaceDocuments: (id: string, expected_revision: number, document_ids: string[], refresh_document_ids: string[] = []) =>
      api.put<Thread>(`${base}/${segment(id)}/documents`, {
        expected_revision, document_ids,
        ...(refresh_document_ids.length ? { refresh_document_ids } : {}),
      }),
    events: (id: string, afterSequence = 0) =>
      api.get<ThreadEvents>(`${base}/${segment(id)}/events?after_sequence=${afterSequence}&limit=200`),
    get: (id: string) => api.get<Thread>(`${base}/${segment(id)}`),
    accept: (id: string, body: Wire["AcceptDraft"]) =>
      api.post<Thread>(`${base}/${segment(id)}/accept`, body),
    shareExample: (id: string, body: Wire["AcceptDraft"]) =>
      api.post<Thread>(`${base}/${segment(id)}/share-example`, body),
    shareExampleState: (id: string) =>
      api.get<{ eligible: boolean; shared: boolean; accepted_revision: number }>(`${base}/${segment(id)}/share-example`),
    retry: (id: string, expected_revision: number) =>
      api.post<Thread>(`${base}/${segment(id)}/retry`, { expected_revision }),
    cancel: (id: string, expected_revision: number) =>
      api.post<Thread>(`${base}/${segment(id)}/cancel`, { expected_revision }),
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

export function threadErrorMessage(error: unknown): string | null {
  if (!(error instanceof ApiError)) return error instanceof Error ? error.message : null;
  try {
    const body = JSON.parse(error.body);
    const detail = body?.detail;
    return typeof detail === "string" ? detail : typeof detail?.message === "string" ? detail.message : error.message;
  } catch { return error.message; }
}
