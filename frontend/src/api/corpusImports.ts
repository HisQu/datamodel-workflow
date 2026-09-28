import { apiUrl } from "../config/api";
import { createApiClient, FetchJSON } from "./client";
import { DocumentRef } from "../types/documentRef";

export interface CorpusRecord {
  document_id: string;
  current: DocumentRef;
  preview: string;
}

export interface CorpusRecordsPage {
  items: CorpusRecord[];
  next_after: string | null;
}

export interface CorpusRecordsQuery {
  after?: string;
  q?: string;
  limit?: number;
  signal?: AbortSignal;
}

export interface ImportRecipe {
  version: 1;
  format: "csv" | "json" | "text";
  id_field?: string;
  text_fields?: string[];
  metadata_fields?: string[];
  csv_delimiter?: string;
  document_id?: string;
}

export interface ImportConnection {
  id: string;
  label: string;
  recipe: ImportRecipe;
  max_records?: number;
}

export interface ImportCapabilities {
  can_import: boolean;
  can_scan?: boolean;
  formats: Array<ImportRecipe["format"]>;
  max_bytes: number;
  max_records: number;
  connections: ImportConnection[];
}

export interface RecentImport {
  import_id: string;
  source: { kind: string; connection_id?: string; locator: string };
  source_sha256: string;
  created_at: string;
  state: "staged" | "activated";
}

export interface ImportRow {
  document_id: string;
  row_locator: string;
  text_sha256?: string;
  revision: string;
  base_revision?: string | null;
  current_revision: string | null;
  status: "added" | "changed" | "unchanged" | "conflict" | "unresolved_removal" | "kept_absent" | "excluded_absent";
  metadata?: Record<string, unknown>;
  absence_decision?: ImportAbsenceDecision | null;
}

export type ImportAbsenceAction = "keep" | "exclude";

export interface ImportAbsenceDecision {
  document_id: string;
  action: ImportAbsenceAction;
  actor_id: string;
  reason: string;
  decided_at: string;
  operation_id: string;
  decision_revision: number;
  reviewed_document: DocumentRef | null;
}

export interface ImportPreview {
  import_id: string;
  activation_ready: boolean;
  next_after?: string | null;
  rows_truncated?: boolean;
  rows_next_after?: string | null;
  project_id: string;
  corpus_id: string;
  owner_id: string;
  source: { kind: string; connection_id?: string; locator: string; upstream_revision?: string };
  source_sha256: string;
  recipe_sha256: string;
  created_at: string;
  retrieved_at?: string;
  recipe?: ImportRecipe;
  rights?: { license?: string; attribution?: string };
  state: "staged" | "activated";
  preview_sha256: string;
  counts: { added: number; changed: number; unchanged: number; conflict: number;
    unresolved_removal?: number; kept_absent?: number; excluded_absent?: number };
  rows: ImportRow[];
  conflicts: unknown[];
}

export interface ImportRecordPreview {
  document_id: string;
  row_locator: string;
  proposed: { document: DocumentRef; sections: string[] } | null;
  current: { document: DocumentRef; sections: string[] } | null;
  base: { document: DocumentRef; sections: string[] } | null;
  metadata: Record<string, unknown>;
  absence_decision?: ImportAbsenceDecision | null;
}

export interface ImportAbsenceDecisionResult {
  decision: ImportAbsenceDecision;
  preview_sha256: string;
  counts: { unresolved_removal: number; kept_absent: number; excluded_absent: number };
  conflict_delta: number;
  row: ImportRow;
}

export interface ImportRowsPage {
  items: ImportRow[];
  next_after: string | null;
  preview_sha256: string;
}

export interface ImportScan {
  scan_id: string;
  operation_id: string;
  created_at: string;
  project_id: string;
  corpus_id: string;
  owner_id: string;
  connection_id: string;
  status: "running" | "failed" | "stopped" | "terminal" | "sealed";
  page_count: number;
  next_after: string | null;
  terminal: boolean;
  failure_kind: string | null;
  first_retrieved_at: string | null;
  last_retrieved_at: string | null;
  observed_scan: true;
  generation_import_id: string | null;
}

export interface ImportScansPage {
  items: ImportScan[];
  next_after: string | null;
}

export function corpusImportApi(fetchJSON: FetchJSON) {
  const client = createApiClient(fetchJSON);
  return {
    records: ({ after, q, limit = 50, signal }: CorpusRecordsQuery = {}) => client.get<CorpusRecordsPage>(
      `/api/corpus/records?${new URLSearchParams({ limit: String(limit), ...(q ? { q } : {}),
        ...(after ? { after } : {}) })}`, { signal }),
    capabilities: () => client.get<ImportCapabilities>("/api/corpus/import-capabilities"),
    recent: () => client.get<{ items: RecentImport[] }>("/api/corpus/imports"),
    upload: (file: File, recipe: ImportRecipe, operationId: string, rights?: { license?: string; attribution?: string }) => {
      const form = new FormData();
      form.set("file", file);
      form.set("recipe", JSON.stringify(recipe));
      form.set("operation_id", operationId);
      if (rights) form.set("rights", JSON.stringify(rights));
      return fetchJSON<ImportPreview>(apiUrl("/api/corpus/imports/upload"), { method: "POST", body: form });
    },
    mongo: (connectionId: string, operationId: string, afterId?: string) =>
      client.post<ImportPreview>("/api/corpus/imports/mongo", {
        connection_id: connectionId, operation_id: operationId,
        ...(afterId ? { after_id: afterId } : {}),
      }),
    startScan: (connectionId: string, operationId: string) => client.post<ImportScan>(
      "/api/corpus/imports/scans", { connection_id: connectionId, operation_id: operationId }),
    scans: (after?: string) => client.get<ImportScansPage>(
      `/api/corpus/imports/scans?${new URLSearchParams({ limit: "50", ...(after ? { after } : {}) })}`),
    scanStatus: (scanId: string) => client.get<ImportScan>(
      `/api/corpus/imports/scans/${encodeURIComponent(scanId)}`),
    resumeScan: (scanId: string) => client.post<ImportScan>(
      `/api/corpus/imports/scans/${encodeURIComponent(scanId)}/resume`),
    stopScan: (scanId: string) => client.post<ImportScan>(
      `/api/corpus/imports/scans/${encodeURIComponent(scanId)}/stop`),
    sealScan: (scanId: string) => client.post<ImportPreview>(
      `/api/corpus/imports/scans/${encodeURIComponent(scanId)}/seal`),
    import: (id: string) => client.get<ImportPreview>(`/api/corpus/imports/${encodeURIComponent(id)}`),
    rows: (id: string, expectedPreviewSha256: string, afterId?: string) => client.get<ImportRowsPage>(
      `/api/corpus/imports/${encodeURIComponent(id)}/rows?${new URLSearchParams({
        expected_preview_sha256: expectedPreviewSha256,
        ...(afterId ? { after_id: afterId } : {}),
      })}`),
    record: (id: string, documentId: string) => client.get<ImportRecordPreview>(
      `/api/corpus/imports/${encodeURIComponent(id)}/record?${new URLSearchParams({ document_id: documentId })}`),
    decideAbsence: (id: string, body: { operation_id: string; document_id: string;
      action: ImportAbsenceAction; reason: string; expected_preview_sha256: string }) =>
      client.post<ImportAbsenceDecisionResult>(
        `/api/corpus/imports/${encodeURIComponent(id)}/absence-decisions`, body),
    activate: (id: string, expectedPreviewSha256: string) => client.post<ImportPreview>(
      `/api/corpus/imports/${encodeURIComponent(id)}/activate`, { expected_preview_sha256: expectedPreviewSha256 }),
  };
}
