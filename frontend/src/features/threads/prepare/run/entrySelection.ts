import { formatDocumentVersionRef, formatSegmentRef } from "../../../../shared/references/contentReferences";
import type { ThreadSubject } from "../threadIntent";

export type SelectionError = "limit";
export const MAXIMUM_ENTRIES = 200;

export function entryReference(entry: ThreadSubject): string {
  return entry.segmentPath === undefined
    ? formatDocumentVersionRef(entry.document)
    : formatSegmentRef(entry.document, entry.segmentPath);
}

/** The same document version, and one of the two is the whole document or lies inside the other. */
function overlap(entry: ThreadSubject, other: ThreadSubject): boolean {
  if (formatDocumentVersionRef(entry.document) !== formatDocumentVersionRef(other.document)) return false;
  const path = entry.segmentPath ?? "";
  const prior = other.segmentPath ?? "";
  return prior === "" || path === "" || prior === path || prior.startsWith(`${path}/`) || path.startsWith(`${prior}/`);
}

/**
 * The newer tick wins: `candidate` replaces every entry it overlaps, at the place of the first, the rest keeping their
 * order; else it is added at the end. A part narrows its whole document (WA-11); a whole document takes the place of
 * its parts (PRV-177).
 */
function withEntry(entries: readonly ThreadSubject[], candidate: ThreadSubject): readonly ThreadSubject[] {
  const first = entries.findIndex((entry) => overlap(entry, candidate));
  if (first === -1) return [...entries, candidate];
  const kept = entries.filter((entry) => !overlap(entry, candidate));
  return [...kept.slice(0, first), candidate, ...kept.slice(first)];
}

/**
 * Why `candidate` can't join: the result is over W-15 S-1's 200 bound references, counted as
 * `entryBindings` sends them.
 */
export function selectionError(entries: readonly ThreadSubject[], candidate: ThreadSubject): SelectionError | null {
  return (entryBindings(withEntry(entries, candidate)).selection?.length ?? 1) > MAXIMUM_ENTRIES ? "limit" : null;
}

export function addEntry(entries: readonly ThreadSubject[], candidate: ThreadSubject): readonly ThreadSubject[] {
  return selectionError(entries, candidate) === null ? withEntry(entries, candidate) : entries;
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
