import { DocumentRef } from "../types/documentRef";
import type { StageCheckpoint, ThreadItem } from "./types";

interface SearchSource {
  source_id: string;
  document: DocumentRef;
  text: string;
  segments: unknown[];
}

export interface SearchReceipt {
  project_id: string;
  corpus_id: string;
  query: string;
  normalized_query: string;
  query_mode: "terms_any";
  ranking: "text_score_desc";
  limit: number;
  visibility_version: number;
  candidate_count: number;
  candidate_cap: number;
  incomplete: boolean;
  omission_reasons: string[];
  hits: Array<{ source: SearchSource; score: number }>;
}

const object = (value: unknown): value is Record<string, unknown> =>
  Boolean(value && typeof value === "object" && !Array.isArray(value));

function isSource(value: unknown): value is SearchSource {
  if (!object(value) || !object(value.document)) return false;
  const document = value.document;
  return typeof value.source_id === "string" &&
    ["project_id", "corpus_id", "document_id", "revision", "text_sha256"]
      .every(key => typeof document[key] === "string") &&
    typeof value.text === "string" && Array.isArray(value.segments);
}

function isReceipt(value: unknown): value is SearchReceipt {
  return object(value) && typeof value.project_id === "string" && typeof value.corpus_id === "string" &&
    typeof value.query === "string" && typeof value.normalized_query === "string" &&
    value.query_mode === "terms_any" && value.ranking === "text_score_desc" &&
    Number.isInteger(value.limit) && Number.isInteger(value.visibility_version) &&
    Number.isInteger(value.candidate_count) && Number.isInteger(value.candidate_cap) &&
    typeof value.incomplete === "boolean" && Array.isArray(value.omission_reasons) &&
    value.omission_reasons.every(reason => typeof reason === "string") &&
    Array.isArray(value.hits) && value.hits.every(hit => object(hit) &&
      typeof hit.score === "number" && Number.isFinite(hit.score) && isSource(hit.source));
}

/** Read only paired corpus_search calls and tool replies from the frozen stage transcript. */
export function searchReceipts(transcript: unknown): SearchReceipt[] {
  if (!Array.isArray(transcript)) return [];
  const pending = new Set<string>();
  const receipts: SearchReceipt[] = [];
  for (const message of transcript) {
    if (!object(message)) continue;
    if (message.role === "assistant" && Array.isArray(message.tool_calls)) {
      for (const call of message.tool_calls) {
        if (object(call) && call.name === "corpus_search" && typeof call.id === "string") pending.add(call.id);
      }
    }
    if (message.role !== "tool" || typeof message.tool_call_id !== "string" ||
        !pending.delete(message.tool_call_id) || typeof message.content !== "string") continue;
    try {
      const result: unknown = JSON.parse(message.content);
      if (isReceipt(result)) receipts.push(result);
    } catch { /* A tool error or older transcript is not a search receipt. */ }
  }
  return receipts;
}

/** Labels for discovered aliases; original prepared-source labels take precedence at the caller. */
export function discoveredSourceDocuments(transcripts: readonly unknown[]): Record<string, string> {
  const documents: Record<string, string> = {};
  const hits = transcripts.flatMap(searchReceipts).flatMap(receipt => receipt.hits);
  for (const { source } of hits) {
    if (!(source.source_id in documents)) documents[source.source_id] = source.document.document_id;
  }
  return documents;
}

/** Keep checkpoint discoveries inside their frozen run, including prior-stage hits. */
export function checkpointSourceDocumentsByRun(items: readonly ThreadItem[]): Map<string, Record<string, string>> {
  const byRun = new Map<string, Record<string, string>>();
  for (const item of items) {
    if (item.type !== "stage_checkpoint") continue;
    const checkpoint = item.body as unknown as StageCheckpoint;
    if (typeof checkpoint.run_id !== "string") continue;
    byRun.set(checkpoint.run_id, { ...byRun.get(checkpoint.run_id),
      ...discoveredSourceDocuments([checkpoint.stage?.transcript]) });
  }
  return byRun;
}
