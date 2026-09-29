import { ApiClient } from "../api/client";
import { ApiError } from "../utils/apiError";
import { PersonalRecipeChoice } from "./recipes";
import { ModelSelection } from "../types/modelCatalog";
import { AcceptanceReceipt, AnnotationDraft, CQCatalogueMenu, CQDecisionRequest, ContinuationPreview, DatamodelBatchPreview, ExtractionCandidate, ExtractionPilot, ExtractionPilotPage, ModelDraftRef, ModelRdfCorrection, PreparePublicationRequest, PublicationPreparation, PublicationReadiness, SavedArtifactCandidate, SavedArtifactSelector, StageReviewDetail, StageReviewRequest, Thread, ThreadBatch, ThreadCapabilities, ThreadEvents, ThreadItem, ThreadTask, WorkflowContextChoice, WorkflowPreview } from "./types";

export interface AnnotationRunRequest { expected_revision: number; target_document_id: string; selection: ModelSelection;
  personal_prompt?: PersonalRecipeChoice; context_choice?: WorkflowContextChoice; expected_prepared_sha256?: string }
export interface ModelRunRequest { expected_revision: number; selection: ModelSelection; document_ids: string[];
  intent_item_id: string; prior_draft_item_id?: string; personal_prompt?: PersonalRecipeChoice;
  context_choice?: WorkflowContextChoice; expected_prepared_sha256?: string; cq_decision_item_id?: string;
  artifact_inputs?: Record<string, SavedArtifactSelector> }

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
    previewBatch: (body: { branch: string; task: "datamodel"; document_ids: string[];
      intent: string; selection: ModelSelection; personal_prompt?: PersonalRecipeChoice;
      context_choice?: WorkflowContextChoice }) =>
      api.post<DatamodelBatchPreview>("/api/thread-batches/preview", body),
    startBatch: (body: { batch_id: string; branch: string; task: "annotation" | "extraction" | "datamodel";
      document_ids: string[]; intent: string; selection: ModelSelection; model_draft?: ModelDraftRef;
      candidate_sha256?: string; personal_prompt?: PersonalRecipeChoice; context_choice?: WorkflowContextChoice;
      expected_prepared_sha256?: string }) =>
      api.post<ThreadBatch>("/api/thread-batches", body),
    saveIntent: (body: { thread_id: string; document_ids: string[]; branch: string; intent: string; task: ThreadTask;
      model_draft?: ModelDraftRef }) =>
      api.post<Thread>(`${base}/intents`, body),
    extractionCandidate: (modelDraft?: ModelDraftRef | null) => {
      const params = new URLSearchParams();
      if (modelDraft) {
        params.set("model_thread_id", modelDraft.model_thread_id);
        params.set("draft_item_id", modelDraft.draft_item_id);
        params.set("draft_revision", String(modelDraft.draft_revision));
      }
      return api.get<ExtractionCandidate>(`${base}/extraction-candidate${modelDraft ? `?${params}` : ""}`);
    },
    extractionPilots: (id: string, after?: string) => api.get<ExtractionPilotPage>(
      `${base}/${segment(id)}/pilots${after ? `?after=${segment(after)}` : ""}`),
    extractionPilot: (id: string, pilotId: string) =>
      api.get<ExtractionPilot>(`${base}/${segment(id)}/pilots/${segment(pilotId)}`),
    registerExtractionPilot: (id: string, body: { pilot_id: string; expected_revision: number; candidate_sha256: string;
      model_draft?: ModelDraftRef }) =>
      api.post<ExtractionPilot>(`${base}/${segment(id)}/pilots`, body),
    extract: (id: string, body: { expected_revision: number; document_id: string; intent_item_id: string;
      candidate_sha256: string; selection: ModelSelection; model_draft?: ModelDraftRef }) =>
      api.post<{ thread: Thread; authority: "draft"; release_authorized: false }>(`${base}/${segment(id)}/extract`, body),
    reviewExtraction: (id: string, body: { expected_revision: number; draft_item_id: string; draft_revision: number;
      decision: "reviewed" | "changes_requested" }) =>
      api.post<{ thread: Thread; authority: "draft"; release_authorized: false }>(
        `${base}/${segment(id)}/extraction-review`, body),
    discussExtractionModel: (id: string, body: { expected_revision: number; new_thread_id: string;
      draft_item_id: string; draft_revision: number; evidence_index: number; reason: string }) =>
      api.post<Thread>(`${base}/${segment(id)}/modelling-exception`, body),
    addNote: (id: string, body: { expected_revision: number; message_id: string; text: string }) =>
      api.post<Thread>(`${base}/${segment(id)}/messages`, body),
    generate: (id: string, body: AnnotationRunRequest) =>
      api.post<Thread>(`${base}/${segment(id)}/run`, body),
    annotationPreview: (id: string, body: AnnotationRunRequest) =>
      api.post<WorkflowPreview>(`${base}/${segment(id)}/annotation-preview`, body),
    generateModel: (id: string, body: ModelRunRequest) =>
      api.post<Thread>(`${base}/${segment(id)}/model`, body),
    modelPreview: (id: string, body: ModelRunRequest) =>
      api.post<WorkflowPreview>(`${base}/${segment(id)}/model-preview`, body),
    saveCQDecision: (id: string, body: CQDecisionRequest) =>
      api.post<Thread>(`${base}/${segment(id)}/cq-decisions`, body),
    cqCatalogue: (id: string) => api.get<CQCatalogueMenu>(`${base}/${segment(id)}/cq-catalogue`),
    cqDecisionItems: (id: string, afterSequence = 0, limit = 50) => {
      const params = new URLSearchParams({ type: "cq_decision", after_sequence: String(afterSequence), limit: String(limit) });
      return api.get<ThreadItem[]>(`${base}/${segment(id)}/items?${params}`);
    },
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
    saveModelDraft: (id: string, body: { expected_revision: number; draft_item_id: string;
      draft_revision: number } & ModelRdfCorrection) =>
      api.put<Thread>(`${base}/${segment(id)}/model-draft`, body),
    draftProvenance: (id: string, draftItemId: string, revision: number) =>
      api.get<{ format: "nt"; sha256: string; content: string }>(
        `${base}/${segment(id)}/drafts/${segment(draftItemId)}/provenance?revision=${encodeURIComponent(String(revision))}`),
    stageReview: (id: string) => api.get<StageReviewDetail>(`${base}/${segment(id)}/stage-review`),
    decideStageReview: (id: string, body: StageReviewRequest) =>
      api.post<Thread>(`${base}/${segment(id)}/stage-review`, body),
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
    shareExample: (id: string, body: { operation_id: string; draft_item_id: string; draft_revision: number; expected_accepted_revision: number }) =>
      api.post<AcceptanceReceipt>(`${base}/${segment(id)}/share-example`, body),
    shareExampleState: (id: string) =>
      api.get<{ eligible: boolean; shared: boolean; accepted_revision: number }>(`${base}/${segment(id)}/share-example`),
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

export function threadErrorMessage(error: unknown): string | null {
  if (!(error instanceof ApiError)) return error instanceof Error ? error.message : null;
  try {
    const body = JSON.parse(error.body);
    const detail = body?.detail;
    return typeof detail === "string" ? detail : typeof detail?.message === "string" ? detail.message : error.message;
  } catch { return error.message; }
}
