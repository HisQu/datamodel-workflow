import { createApiClient, FetchJSON } from "./client";
import { DocumentRef } from "../types/documentRef";

export interface SourceDerivativeRecipe {
  kind: string;
  version: string;
  label: string;
  description: string;
}

export interface SegmentRef {
  document: DocumentRef;
  segment_id: string;
  start: number;
  end: number;
}

export interface DerivedSegment {
  reference: SegmentRef;
  text: string;
  text_sha256: string;
}

export interface SegmentationProposal {
  name: string;
  revision: string;
  source: DocumentRef;
  recipe_kind: string;
  recipe_version: string;
  segments: DerivedSegment[];
}

export interface ReviewedDerivative extends SegmentationProposal {
  reviewed_by: string;
  review_reason: string;
  reviewed_at: string;
}

export interface StoredDerivative {
  derivative: ReviewedDerivative;
  current_source: boolean;
}

export type DerivativeSummary = Omit<ReviewedDerivative, "segments"> & { segment_count: number };

export interface StoredDerivativeSummary {
  derivative: DerivativeSummary;
  current_source: boolean;
}

export interface DerivativePreview {
  proposal: SegmentationProposal;
  current: DocumentRef;
}

export interface DerivativeRequest {
  expected_revision: string;
  name: string;
  recipe_kind: string;
  recipe_version: string;
}

export function corpusDerivativeApi(fetchJSON: FetchJSON, documentId: string) {
  const client = createApiClient(fetchJSON);
  return {
    list: (before?: string) => client.get<{ items: StoredDerivativeSummary[]; next_before: string | null }>(
      `/api/corpus/derivatives?${new URLSearchParams({ document_id: documentId, limit: "50",
        ...(before ? { before } : {}) })}`),
    detail: (name: string, revision: string) => client.get<StoredDerivative>(
      `/api/corpus/derivative?${new URLSearchParams({ document_id: documentId, name, revision })}`),
    preview: (request: DerivativeRequest) => client.post<DerivativePreview>(
      "/api/corpus/derivatives/preview", { document_id: documentId, ...request }),
    save: (request: DerivativeRequest & { reason: string }) => client.post<StoredDerivative>(
      "/api/corpus/derivatives", { document_id: documentId, ...request }),
  };
}
