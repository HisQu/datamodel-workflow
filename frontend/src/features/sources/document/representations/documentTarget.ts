import { representationOf, type Representation } from "./documentRepresentations";

/**
 * What a document's address says about the view beside its text, so a shared address opens the same representation
 * and the same card after a reload (document-view.md §1, "Text, layers and links"). The path keeps the exact document
 * version and its `#segment`; these search parameters add the representation and the chosen record by its existing
 * reference: a statement by its key (`<result>#<number>`), an annotation set by its key, a span by its id.
 */
export interface DocumentTarget {
  readonly shown: Representation | null;
  /** A statement's key, `<result source>#<number>`. */
  readonly statement: string | null;
  /** The chosen annotation set's key. */
  readonly set: string | null;
  /** The chosen annotation span's id in that set. */
  readonly span: string | null;
}

export const SHOWN_PARAMETER = "shown";
export const STATEMENT_PARAMETER = "statement";
export const SET_PARAMETER = "set";
export const SPAN_PARAMETER = "span";

export function documentTargetOf(search: URLSearchParams): DocumentTarget {
  return {
    shown: representationOf(search.get(SHOWN_PARAMETER)),
    statement: search.get(STATEMENT_PARAMETER),
    set: search.get(SET_PARAMETER),
    span: search.get(SPAN_PARAMETER),
  };
}

/** `search` with `change` applied; a `null` value removes its parameter, other parameters stay. */
export function withDocumentTarget(search: URLSearchParams, change: Partial<DocumentTarget>): URLSearchParams {
  const updated = new URLSearchParams(search);
  const names: Record<keyof DocumentTarget, string> = {
    shown: SHOWN_PARAMETER,
    statement: STATEMENT_PARAMETER,
    set: SET_PARAMETER,
    span: SPAN_PARAMETER,
  };
  for (const [field, value] of Object.entries(change) as [keyof DocumentTarget, string | null][]) {
    if (value === null) updated.delete(names[field]);
    else updated.set(names[field], value);
  }
  return updated;
}
