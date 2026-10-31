import type { ItemEdit } from "../../../api/content/changeSetsApi";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";

/**
 * The copies the step drawer made while a Workflow is edited, each by the exact version it was
 * copied from (WD-1+3 D-8b, built provisionally, awaiting acceptance). The draft pins a copy where
 * it runs the step itself; the Workflow's save carries each into the placements of its source
 * deeper in its tree, which module B moves and checks.
 */
export type CarriedCopies = ReadonlyMap<string, string>;

export const NO_CARRIED_COPIES: CarriedCopies = new Map();

/**
 * The copies after the drawer saved `edited` as `saved`: a carried copy saved again moves its
 * pair on; a save under a new item ID is a new copy of `edited`. The next version of the project's
 * own step is no copy: it records no source.
 */
export function withSavedStep(copies: CarriedCopies, edited: string, saved: string): CarriedCopies {
  const source = [...copies].find(([, copy]) => copy === edited)?.[0];
  if (source !== undefined) {
    return new Map(copies).set(source, saved);
  }
  return parseDocumentVersionRef(edited)?.documentId === parseDocumentVersionRef(saved)?.documentId ? copies : new Map(copies).set(edited, saved);
}

/** The Workflow's own edit with the copies to carry and the version the editor `opened`; the edit
 * itself where there are none. */
export function carrying(edit: ItemEdit, copies: CarriedCopies, opened: string): ItemEdit {
  if (copies.size === 0 || (edit.operation !== "replace" && edit.operation !== "derive")) {
    return edit;
  }
  return { operation: "carry", edit, copies: [...copies].map(([source, version]) => ({ source, version })), opened };
}
