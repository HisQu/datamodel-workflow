import {
  ANY_ATTACHED,
  WHOLE_TEXT,
  type AttachedFilter,
  type SearchIn,
  type SearchScoring,
} from "../../../api/content/searchApi";
import { narrowingCount } from "../attached/attachedFilter";

/**
 * What the search keeps, and with it the Documents sidebar's lists (F88): the data attached to
 * the documents, and where the words are matched (F141). A search limited to a kind of segment
 * matches its words there, and its labels only where they lie in it.
 */
export interface SearchFilters {
  readonly attached: AttachedFilter;
  readonly searchIn: SearchIn;
  /** How the text's matches are scored; the lists don't use it. */
  readonly scoring: SearchScoring;
  /**
   * What one hit is: a kind of segment that repeats, such as a register's subentry, found with the
   * segment that leads it (#218); `null` for whole documents, the default. The lists don't use it.
   */
  readonly unit: string | null;
}

export const NO_SEARCH_FILTERS: SearchFilters = {
  attached: ANY_ATTACHED,
  searchIn: WHOLE_TEXT,
  scoring: "bm25",
  unit: null,
};

/** How many choices narrow the search, move it, score it or split its hits otherwise; 0 searches every document's whole text by BM25. */
export function filterCount(filters: SearchFilters): number {
  const moved = filters.searchIn.kind === "statements" || filters.searchIn.segmentType !== null;
  return (
    narrowingCount(filters.attached) +
    (moved ? 1 : 0) +
    (filters.scoring === "bm25" ? 0 : 1) +
    (filters.unit === null ? 0 : 1)
  );
}

/** The kind of segment the labels named are taken from: the one the text is searched in, or none. */
export function labelSegmentType(filters: SearchFilters): string | null {
  return filters.searchIn.kind === "text" ? filters.searchIn.segmentType : null;
}

/** The kinds of segment the corpora declare, each once, shallowest first as each corpus lists them. */
export function segmentTypesOf(corpora: readonly { readonly segmentTypes: readonly string[] }[]): readonly string[] {
  return [...new Set(corpora.flatMap((corpus) => corpus.segmentTypes))];
}

/** The kinds of segment that repeat in the corpora, each once, shallowest first: what a hit can be (#218). */
export function unitTypesOf(corpora: readonly { readonly unitTypes: readonly string[] }[]): readonly string[] {
  return [...new Set(corpora.flatMap((corpus) => corpus.unitTypes))];
}
