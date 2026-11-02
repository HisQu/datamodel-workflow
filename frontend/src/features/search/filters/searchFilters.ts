import { ANY_ATTACHED, type AttachedFilter } from "../../../api/content/searchApi";
import { narrowingCount } from "../attached/attachedFilter";

/**
 * What the search keeps, and with it the Documents sidebar's lists (F88): the data attached to
 * the documents, and the kind of segment searched (F141). A search limited to a kind of segment
 * matches its words there, and its labels only where they lie in it.
 */
export interface SearchFilters {
  readonly attached: AttachedFilter;
  /** `null`: the whole document. */
  readonly segmentType: string | null;
}

export const NO_SEARCH_FILTERS: SearchFilters = { attached: ANY_ATTACHED, segmentType: null };

/** How many choices narrow the search; 0 keeps every document. */
export function filterCount(filters: SearchFilters): number {
  return narrowingCount(filters.attached) + (filters.segmentType === null ? 0 : 1);
}

/** The kinds of segment the corpora declare, each once, shallowest first as each corpus lists them. */
export function segmentTypesOf(corpora: readonly { readonly segmentTypes: readonly string[] }[]): readonly string[] {
  return [...new Set(corpora.flatMap((corpus) => corpus.segmentTypes))];
}
