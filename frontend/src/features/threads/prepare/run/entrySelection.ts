import { formatDocumentVersionRef, formatSegmentRef } from "../../../../shared/references/contentReferences";
import type { ThreadSubject } from "../threadIntent";

export type SelectionError = "limit" | "overlap";
export const MAXIMUM_ENTRIES = 200;

export function entryReference(entry: ThreadSubject): string {
  return entry.segmentPath === undefined ? formatDocumentVersionRef(entry.document) : formatSegmentRef(entry.document, entry.segmentPath);
}

export function selectionError(entries: readonly ThreadSubject[], candidate: ThreadSubject): SelectionError | null {
  if (entries.length >= MAXIMUM_ENTRIES) return "limit";
  const path = candidate.segmentPath ?? "";
  const overlaps = entries.some((entry) => {
    if (formatDocumentVersionRef(entry.document) !== formatDocumentVersionRef(candidate.document)) return false;
    const prior = entry.segmentPath ?? "";
    return prior === "" || path === "" || prior === path || prior.startsWith(`${path}/`) || path.startsWith(`${prior}/`);
  });
  return overlaps ? "overlap" : null;
}

export function addEntry(entries: readonly ThreadSubject[], candidate: ThreadSubject): readonly ThreadSubject[] {
  return selectionError(entries, candidate) === null ? [...entries, candidate] : entries;
}

/**
 * What a start from one entry works on (#104): the entry first, as the Run's subject, then the segment the server
 * names as its context, as a vita's head leads each of its regests, so the Run reads a regest with its head.
 */
export function withContext(entry: ThreadSubject, contextPath: string | null): readonly [ThreadSubject, ...ThreadSubject[]] {
  return contextPath === null ? [entry] : [entry, { document: entry.document, label: entry.label, segmentPath: contextPath, leads: true }];
}

/** Without the entry at `index`, and without the segment that leads it, which goes with it (#104). */
export function removeEntry(entries: readonly ThreadSubject[], index: number): ThreadSubject[] {
  return entries.filter((entry, position) => position !== index && !(position === index + 1 && entry.leads === true));
}

/** Omit selection for one subject so existing start requests keep their shape. */
export function entryBindings(entries: readonly ThreadSubject[]): { subject: string | null; selection?: string[] } {
  const references = entries.map(entryReference);
  return { subject: references[0] ?? null, ...(references.length > 1 ? { selection: references } : {}) };
}
