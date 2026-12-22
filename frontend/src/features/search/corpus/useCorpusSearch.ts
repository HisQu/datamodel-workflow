import { useCallback, useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { listCorpora, type CorpusSummary } from "../../../api/content/corporaApi";
import {
  ALL_CORPORA,
  FUZZY_FEATURE,
  readSearchEngine,
  searchCorpora,
  type CorpusSearchHit,
  type CorpusSearchResult,
  type CorpusSearchScope,
} from "../../../api/content/searchApi";
import {
  formatCollectionVersionRef,
  parseCollectionVersionRef,
  type CollectionVersionRef,
  type ContentAddress,
} from "../../../shared/references/contentReferences";
import { useQueryAfterTypingPause } from "../../../shared/loading/afterTypingPause";
import { useLoad, type LoadState } from "../../../shared/loading/useLoad";
import { useRefreshWhileVisible } from "../../../shared/loading/useRefreshWhileVisible";
import { NO_SEARCH_FILTERS, type SearchFilters } from "../filters/searchFilters";
import type { FuzzySupport } from "../query/SearchSyntaxHelp";
import { findNamedAddress, type NamedAddress } from "./documentAddress";

/** Hits per page: the first, and each "Show more" after it. */
const HITS_PER_STEP = 20;
const NO_HITS: readonly CorpusSearchHit[] = [];

/** The pages shown before the one asked for: of one search, as typed and scoped, over the corpus versions its first page found. */
interface EarlierPages {
  readonly search: string;
  readonly versions: string;
  readonly hits: readonly CorpusSearchHit[];
}
const NO_PAGES: EarlierPages = { search: "", versions: "", hits: NO_HITS };
const versionsOf = (result: CorpusSearchResult) => result.corpusVersions.map(formatCollectionVersionRef).join(" ");
/** How soon a search whose index is being prepared runs again (the server prepares it in the background). */
const PREPARING_RETRY_MS = 5000;
const NO_CORPORA: readonly CorpusSummary[] = [];

/** What a host may hold for the search; without it, the search keeps its own. */
export interface CorpusSearchHosting {
  projectId: string;
  /**
   * The corpora as a host that already holds them gives them: the Documents sidebar's list and
   * the ones it leaves out (F20). The search then neither loads them nor offers a choice of its own.
   */
  corpora?: { readonly list: readonly CorpusSummary[]; readonly excluded: ReadonlySet<string> };
  /** One exact corpus version to search, such as the one a Thread binds: no choice of corpora then. */
  version?: CollectionVersionRef;
  /**
   * The filters as a host that shares them gives them: the Documents sidebar's lists follow the
   * same data attached and kind of segment (F88, F141).
   */
  filters?: { readonly value: SearchFilters; readonly onChange: (filters: SearchFilters) => void };
  /** The field's text as a host that follows it gives it: the Documents sidebar sets its lists aside while there is a query. */
  query?: { readonly value: string; readonly onChange: (query: string) => void };
}

/** What the search found: the documents its text matches, or the one document, version or segment its text names (F135). */
export type Found =
  | { readonly kind: "hits"; readonly result: CorpusSearchResult }
  | { readonly kind: "named"; readonly named: NamedAddress };

/**
 * An answer with what it answers, made by the request that asked: the search (its identity, without the page), the
 * scope searched and the earlier pages it follows.
 */
export interface SearchAnswer {
  readonly search: string;
  readonly scope: CorpusSearchScope;
  readonly earlier: readonly CorpusSearchHit[];
  readonly found: Found;
}

/** One result: what it opens, and the document it shows. */
export interface ResultRow {
  readonly id: string;
  readonly address: ContentAddress;
  /** The document's key, in full and as its corpus writes it short (F136). */
  readonly key: string;
  readonly shortKey: string | null;
  /** The document as the search found it; `null` for one named by its reference. */
  readonly hit: CorpusSearchHit | null;
}

export interface CorpusSearchState {
  readonly query: string;
  readonly changeQuery: (query: string) => void;
  /** Enter: the first result, once the search has answered what was typed. */
  readonly takeFirst: () => void;
  readonly filters: SearchFilters;
  readonly changeFilters: (filters: SearchFilters) => void;
  readonly excluded: ReadonlySet<string>;
  readonly changeExcluded: (excluded: ReadonlySet<string>) => void;
  /** The search's own corpus listing; loaded only where no host gives the corpora. */
  readonly corpora: LoadState<readonly CorpusSummary[]>;
  readonly corpusList: readonly CorpusSummary[];
  readonly searchedCorpora: readonly CorpusSummary[];
  /** `null` when the user unticked every corpus. */
  readonly scope: CorpusSearchScope | null;
  readonly fuzzy: FuzzySupport;
  readonly results: LoadState<SearchAnswer | null>;
  /**
   * `rows`, `total`, `indexPreparing`, `hasMore` and `namesCorpora` all come from one answer: the last one that came,
   * kept while the next loads and dropped when a search fails. `stale` says it answers another search than the one
   * asked now (another query, scope or filter): its rows stay for the layout and are not to be acted on
   * (IM-DOCUMENTS, 16 Nov: "the navigation keeps its proportions while a search runs"). "Show more" asks the same
   * search, so its rows stay live. An answer applies only to the state it was started for: the request makes the
   * record, and a render keeps or drops it, never stamps it.
   */
  readonly rows: readonly ResultRow[] | null;
  readonly stale: boolean;
  /** A hit names its corpus only where its answer searched several; over one the name would repeat (C2). */
  readonly namesCorpora: boolean;
  /** How many hits the search matches in all; `null` without hits to count. */
  readonly total: number | null;
  /** The server is still preparing a corpus version's search index: only key matches are listed, and the search runs again by itself. */
  readonly indexPreparing: boolean;
  readonly hasMore: boolean;
  readonly showMore: () => void;
  readonly reload: () => void;
}

/** The corpora still ticked; `null` when the user unticked them all. */
function scopeOf(corpora: readonly CorpusSummary[], excluded: ReadonlySet<string>): CorpusSearchScope | null {
  if (excluded.size === 0) return ALL_CORPORA;
  const corpusIds = corpora.map((corpus) => corpus.corpusId).filter((corpusId) => !excluded.has(corpusId));
  return corpusIds.length === 0 ? null : { corpusIds, versions: [] };
}

/**
 * A document hit opens its whole document, at the version found (F140), never only its best
 * segment; a unit hit opens its unit: the unit searched for (#218), where a Run started from it
 * works on it with its head (#104), or the part a citation names (F140). A hit is its corpus
 * version, its document and its unit.
 */
function rowsOf(found: Found, earlier: readonly CorpusSearchHit[]): readonly ResultRow[] {
  if (found.kind === "named") {
    const { address, documentKey, hit } = found.named;
    return [{ id: "named", address, key: documentKey, shortKey: hit?.shortKey ?? null, hit }];
  }
  return [...earlier, ...found.result.hits].map((hit) => ({
    id: `${formatCollectionVersionRef(hit.corpusVersion)} ${hit.document.documentId}@${hit.document.version}#${hit.unitPath ?? ""}`,
    address: { document: hit.document, segmentPath: hit.unitPath },
    key: hit.documentKey,
    shortKey: hit.shortKey,
    hit,
  }));
}

/**
 * The state, request and Enter handling of DMW's one search (content.md D-16; the search guide,
 * `docs/components/content-search.md`): the query after a typing pause, the corpora and filters a
 * host holds or the search keeps, `GET /projects/{project}/search` through `searchCorpora`, and
 * "Show more" as the next page after the hits shown, which stay. Where results open (`opensResults`), a key or reference with a
 * version or segment names that part, as the one result (F135). `activate` does what a result
 * does; Enter takes the first result of what was typed, never of an older query.
 */
export function useCorpusSearch(
  hosting: CorpusSearchHosting,
  opensResults: boolean,
  activate: (row: ResultRow) => void,
): CorpusSearchState {
  const { projectId, corpora: hosted, version, filters: hostedFilters, query: hostedQuery } = hosting;
  const [ownQuery, setOwnQuery] = useState("");
  const query = hostedQuery?.value ?? ownQuery;
  const [ownExcluded, setExcluded] = useState<ReadonlySet<string>>(new Set());
  const excluded = hosted?.excluded ?? ownExcluded;
  const [ownFilters, setOwnFilters] = useState<SearchFilters>(NO_SEARCH_FILTERS);
  const filters = hostedFilters?.value ?? ownFilters;
  // The pages before the one asked for count only for the search they came from: any change of what is
  // searched, wherever it comes from (the host's corpora, its filters, the field), starts at the first again.
  const [earlierPages, setEarlierPages] = useState<EarlierPages>(NO_PAGES);
  const searched = useQueryAfterTypingPause(query);
  const engine = useLoad(readSearchEngine).state;
  const hostedCorpora = hosted !== undefined;
  const corpora = useLoad(
    useCallback(
      (signal: AbortSignal) => (hostedCorpora ? Promise.resolve(NO_CORPORA) : listCorpora(projectId, signal)),
      [projectId, hostedCorpora],
    ),
  ).state;
  const corpusList = hosted?.list ?? (corpora.status === "loaded" ? corpora.value : NO_CORPORA);
  // By its text, so a host that builds the same version anew each render doesn't search again.
  const versionKey = version === undefined ? null : formatCollectionVersionRef(version);
  const scope = useMemo((): CorpusSearchScope | null => {
    if (versionKey === null) return scopeOf(corpusList, excluded);
    const exact = parseCollectionVersionRef(versionKey);
    return exact === null ? null : { corpusIds: [], versions: [exact] };
  }, [corpusList, excluded, versionKey]);
  const searchIdentity = JSON.stringify([searched, scope, filters, opensResults]);
  const earlier = earlierPages.search === searchIdentity ? earlierPages.hits : NO_HITS;
  const offset = earlier.length;
  const earlierVersions = earlierPages.versions;
  const searchedCorpora = corpusList.filter((corpus) =>
    versionKey === null ? !excluded.has(corpus.corpusId) : corpus.corpusId === version?.collectionId,
  );
  // The field's `/clear` (Simeon's command): the server reads it and answers `cleared`; the search
  // then clears its own settings, only while the field still says what was searched, never over
  // newer typing. Set after each render, so the answer reaches the latest field and filters.
  const clearAnswered = useRef<(cleared: string) => void>(() => undefined);
  const load = useCallback(
    async (signal: AbortSignal): Promise<SearchAnswer | null> => {
      if (searched === "" || scope === null) return null;
      const asked = { search: searchIdentity, scope, earlier };
      const named = opensResults
        ? await findNamedAddress(projectId, searched, { scope, attached: filters.attached }, signal)
        : null;
      if (named !== null) return { ...asked, found: { kind: "named", named } };
      const request = {
        query: searched,
        scope,
        searchIn: filters.searchIn,
        attached: filters.attached,
        scoring: filters.scoring,
        unit: filters.unit,
        offset,
        limit: HITS_PER_STEP,
      };
      const result = await searchCorpora(projectId, request, signal);
      // A later page over other corpus versions than the first (an import meanwhile) starts the list again.
      if (offset > 0 && versionsOf(result) !== earlierVersions) {
        if (!signal.aborted) setEarlierPages(NO_PAGES);
        return null;
      }
      if (result.cleared && !signal.aborted) clearAnswered.current(searched);
      return { ...asked, found: { kind: "hits", result } };
    },
    [projectId, searched, scope, filters, searchIdentity, earlier, offset, earlierVersions, opensResults],
  );
  const { state: results, reload, refresh } = useLoad(load);
  // Kept as it came; a new answer replaces it, a failure drops it, a load keeps it. Render-time adjustment, as
  // `useLoad`'s own.
  const [kept, setKept] = useState<SearchAnswer | null>(null);
  const answer = results.status === "loading" ? kept : results.status === "failed" ? null : results.value;
  if (answer !== kept) setKept(answer);
  // By identity, not by the load: the scope changes at a tick a render before the load starts again.
  const stale = answer !== null && answer.search !== searchIdentity;
  const rows = answer === null ? null : rowsOf(answer.found, answer.earlier);
  const shownPage = answer?.found.kind === "hits" ? answer.found.result : null;
  // The server says where the next page starts, within what a search may list.
  const hasMore = shownPage?.nextOffset != null;
  const indexPreparing = shownPage?.index === "preparing";
  // Nobody waits on a request for the index (SG-8): the search asks again, keeping what it
  // shows, until the server has prepared it.
  useRefreshWhileVisible(refresh, indexPreparing && !stale ? PREPARING_RETRY_MS : null);
  const activateFirst = () => {
    const first = stale ? undefined : rows?.[0];
    if (first !== undefined) activate(first);
  };
  // Enter before the search has answered takes the answer to what was typed, never an older one.
  const enterPressedFor = useRef<string | null>(null);
  const activateFirstOnceAnswered = useEffectEvent(activateFirst);
  useEffect(() => {
    if (enterPressedFor.current !== searched || results.status === "loading") return;
    enterPressedFor.current = null;
    activateFirstOnceAnswered();
  }, [results, searched]);
  const takeFirst = () => {
    const typed = query.trim();
    if (typed === "") return;
    if (typed === searched && results.status !== "loading" && !stale) activateFirst();
    else enterPressedFor.current = typed;
  };
  const changeQuery = (next: string) => {
    (hostedQuery?.onChange ?? setOwnQuery)(next);
    enterPressedFor.current = null;
  };
  const changeFilters = (next: SearchFilters) => {
    (hostedFilters?.onChange ?? setOwnFilters)(next);
  };
  useEffect(() => {
    clearAnswered.current = (cleared) => {
      if (query.trim() === cleared) {
        changeFilters(NO_SEARCH_FILTERS);
        changeQuery("");
      }
    };
  });
  const fuzzy: FuzzySupport =
    engine.status !== "loaded"
      ? "unknown"
      : engine.value.features.includes(FUZZY_FEATURE)
        ? "available"
        : "unavailable";
  return {
    query,
    changeQuery,
    takeFirst,
    filters,
    changeFilters,
    excluded,
    changeExcluded: setExcluded,
    corpora,
    corpusList,
    searchedCorpora,
    scope,
    fuzzy,
    results,
    rows,
    stale,
    // All corpora (no IDs, no versions) are the ones listed.
    namesCorpora:
      answer !== null && (answer.scope.corpusIds.length + answer.scope.versions.length || corpusList.length) > 1,
    total: indexPreparing || shownPage === null ? null : shownPage.total,
    indexPreparing,
    hasMore,
    showMore: () => {
      if (rows === null || shownPage === null) return;
      const hits = rows.flatMap((row) => (row.hit === null ? [] : [row.hit]));
      setEarlierPages({
        search: searchIdentity,
        versions: offset === 0 ? versionsOf(shownPage) : earlierVersions,
        hits,
      });
    },
    reload,
  };
}
