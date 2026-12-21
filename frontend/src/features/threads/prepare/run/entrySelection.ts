import { formatDocumentVersionRef, formatSegmentRef } from "../../../../shared/references/contentReferences";
import type { ThreadSubject } from "../threadIntent";

export type SelectionError = "limit" | "overlap";
export const MAXIMUM_ENTRIES = 200;

export function entryReference(entry: ThreadSubject): string {
  return entry.segmentPath === undefined
    ? formatDocumentVersionRef(entry.document)
    : formatSegmentRef(entry.document, entry.segmentPath);
}

/**
 * Why `candidate` can't join: over W-15 S-1's 200 bound references, counted as `entryBindings` sends them
 * (contexts included), or overlapping.
 */
export function selectionError(entries: readonly ThreadSubject[], candidate: ThreadSubject): SelectionError | null {
  if ((entryBindings([...entries, candidate]).selection?.length ?? 1) > MAXIMUM_ENTRIES) return "limit";
  const path = candidate.segmentPath ?? "";
  const overlaps = entries.some((entry) => {
    if (formatDocumentVersionRef(entry.document) !== formatDocumentVersionRef(candidate.document)) return false;
    const prior = entry.segmentPath ?? "";
    return (
      prior === "" || path === "" || prior === path || prior.startsWith(`${path}/`) || path.startsWith(`${prior}/`)
    );
  });
  return overlaps ? "overlap" : null;
}

export function addEntry(entries: readonly ThreadSubject[], candidate: ThreadSubject): readonly ThreadSubject[] {
  return selectionError(entries, candidate) === null ? [...entries, candidate] : entries;
}

/**
 * An entry with the segment the server names as its context (#104), as a vita's head leads each of its regests: the
 * entry holds it, so it comes and goes with the entry, and the Run reads a regest with its head.
 */
export function withContext(entry: ThreadSubject, contextPath: string | null): ThreadSubject {
  return contextPath === null ? entry : { ...entry, context: contextPath };
}

/** Omit selection for one subject so existing start requests keep their shape; each entry is read with its context, a shared one once. */
export function entryBindings(entries: readonly ThreadSubject[]): { subject: string | null; selection?: string[] } {
  const references = [
    ...new Set(
      entries.flatMap((entry) => [
        entryReference(entry),
        ...(entry.context === undefined ? [] : [formatSegmentRef(entry.document, entry.context)]),
      ]),
    ),
  ];
  return { subject: references[0] ?? null, ...(references.length > 1 ? { selection: references } : {}) };
}
