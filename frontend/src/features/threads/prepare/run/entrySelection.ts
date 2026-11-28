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

/** A path's last step names no ordinal: its segment is the leading child that heads its siblings (content D-4). */
const leads = (path: string) => !(path.split("/").at(-1) ?? "").includes(".");
const parentOf = (path: string) => path.slice(0, Math.max(path.lastIndexOf("/"), 0));

/**
 * What a start from one entry works on (#104): a segment first, as the Run's subject, then the leading child among
 * its siblings where it has one, as a vita's head heads each of its regests, so the Run reads the segment with its
 * head and no other sibling. The leading child itself, a segment without one, or a whole document comes alone.
 * `paths` are the document's segment paths.
 */
export function segmentEntries(entry: ThreadSubject, paths: readonly string[]): readonly [ThreadSubject, ...ThreadSubject[]] {
  const { segmentPath } = entry;
  if (segmentPath === undefined || leads(segmentPath)) return [entry];
  const head = paths.find((path) => path !== "" && leads(path) && parentOf(path) === parentOf(segmentPath));
  return head === undefined ? [entry] : [entry, { document: entry.document, label: entry.label, segmentPath: head }];
}

/** Omit selection for one subject so existing start requests keep their shape. */
export function entryBindings(entries: readonly ThreadSubject[]): { subject: string | null; selection?: string[] } {
  const references = entries.map(entryReference);
  return { subject: references[0] ?? null, ...(references.length > 1 ? { selection: references } : {}) };
}
