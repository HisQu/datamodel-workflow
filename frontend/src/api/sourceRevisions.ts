import { createApiClient, FetchJSON } from "./client";
import { DocumentRef } from "../types/documentRef";
import type { SourceDerivativeRecipe } from "./corpusDerivatives";
export type { DocumentRef } from "../types/documentRef";

export interface SourceRevisionSummary {
  document: DocumentRef;
  parent: DocumentRef | null;
  author_id: string;
  reason: string;
  created_at: string;
  origin: string;
}

export interface SourceRevision extends SourceRevisionSummary {
  sections: string[];
}

export interface SourceView {
  revision: SourceRevision;
  current: DocumentRef;
  original: DocumentRef;
  can_edit: boolean;
  activated: boolean;
  derivative_recipes: SourceDerivativeRecipe[];
}

export interface SourcePreview {
  diff: string;
  current: DocumentRef | null;
}

export interface SourceConflictDetail {
  message: string;
  current: DocumentRef | null;
  candidate: DocumentRef | null;
}

export function sourceRevisionApi(fetchJSON: FetchJSON, documentId: string) {
  const client = createApiClient(fetchJSON);
  const query = (extra: Record<string, string> = {}) => new URLSearchParams({ document_id: documentId, ...extra }).toString();
  return {
    current: () => client.get<SourceView>(`/api/corpus/source?${query()}`),
    history: (before?: string) => client.get<{ items: SourceRevisionSummary[]; next_before: string | null }>(
      `/api/corpus/history?${query({ limit: "50", ...(before ? { before } : {}) })}`),
    revision: (id: string) => client.get<SourceView>(`/api/corpus/source?${query({ revision: id })}`),
    preview: (body: { expected_revision: string; sections: string[]; reason: string }) =>
      client.post<SourcePreview>(`/api/corpus/preview`, { document_id: documentId, ...body }),
    save: (body: { expected_revision: string; sections: string[]; reason: string; operation_id: string }) =>
      client.post<SourceView>(`/api/corpus/revisions`, { document_id: documentId, ...body }),
  };
}
