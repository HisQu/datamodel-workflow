import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { listCorpora, type CorpusSummary } from "../../../api/content/corporaApi";
import { ALL_CORPORA, ANY_ATTACHED, FUZZY_FEATURE, readSearchEngine, searchCorpora, type AttachedFilter, type CorpusSearchHit, type CorpusSearchResult, type CorpusSearchScope } from "../../../api/content/searchApi";
import { formatCollectionVersionRef, parseCollectionVersionRef, type CollectionVersionRef } from "../../../shared/references/contentReferences";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useQueryAfterTypingPause } from "../../../shared/loading/afterTypingPause";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import AttachedFilterControls from "../attached/AttachedFilterControls";
import AttachedStatus from "../attached/AttachedStatus";
import HighlightedSnippet from "../query/HighlightedSnippet";
import SearchQueryField from "../query/SearchQueryField";
import type { FuzzySupport } from "../query/SearchSyntaxHelp";
import CorpusChoice from "./CorpusChoice";
import { isFuzzyRefusal } from "./fuzzyRefusal";

/** Hits per "Show more". */
const HITS_PER_STEP = 20;
const NO_CORPORA: readonly CorpusSummary[] = [];

/** The corpora still ticked; `null` when the user unticked them all. */
function scopeOf(corpora: readonly CorpusSummary[], excluded: ReadonlySet<string>): CorpusSearchScope | null {
  if (excluded.size === 0) return ALL_CORPORA;
  const corpusIds = corpora.map((corpus) => corpus.corpusId).filter((corpusId) => !excluded.has(corpusId));
  return corpusIds.length === 0 ? null : { corpusIds, versions: [] };
}

export interface CorpusSearchProps {
  projectId: string;
  /** The host decides where a hit opens: a document pane, a Thread's input list, … */
  onSelectHit: (hit: CorpusSearchHit) => void;
  /**
   * The corpora as a host that already holds them gives them: the Documents sidebar's list and
   * the ones it leaves out (F20). The search then neither loads them nor offers a choice of its own.
   */
  corpora?: { readonly list: readonly CorpusSummary[]; readonly excluded: ReadonlySet<string> };
  /** One exact corpus version to search, such as the one a Thread binds: no choice of corpora then. */
  version?: CollectionVersionRef;
  /**
   * The attached-data filter as a host that shares it gives it: the Documents sidebar's lists
   * follow the same filter (F88). Without it, the search keeps its own.
   */
  attached?: { readonly filter: AttachedFilter; readonly onFilterChange: (filter: AttachedFilter) => void };
}

/**
 * DMW's one search over the project's corpora (F20, F31, F91; content.md D-16): a query in the
 * search syntax, the corpora to cover, the data the documents must have attached, and the
 * documents found with their best segment and their most developed form. It neither routes
 * nor starts work; the host does both through `onSelectHit`.
 */
export default function CorpusSearch({ projectId, onSelectHit, corpora: hosted, version, attached: hostedFilter }: CorpusSearchProps) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const [ownExcluded, setExcluded] = useState<ReadonlySet<string>>(new Set());
  const excluded = hosted?.excluded ?? ownExcluded;
  const [ownFilter, setOwnFilter] = useState<AttachedFilter>(ANY_ATTACHED);
  const filter = hostedFilter?.filter ?? ownFilter;
  const [limit, setLimit] = useState(HITS_PER_STEP);
  const searched = useQueryAfterTypingPause(query);
  const engine = useLoad(readSearchEngine).state;
  const hostedCorpora = hosted !== undefined;
  const corpora = useLoad(useCallback(
    (signal: AbortSignal) => (hostedCorpora ? Promise.resolve(NO_CORPORA) : listCorpora(projectId, signal)),
    [projectId, hostedCorpora],
  )).state;
  const corpusList = hosted?.list ?? (corpora.status === "loaded" ? corpora.value : NO_CORPORA);
  // By its text, so a host that builds the same version anew each render doesn't search again.
  const versionKey = version === undefined ? null : formatCollectionVersionRef(version);
  const scope = useMemo((): CorpusSearchScope | null => {
    if (versionKey === null) return scopeOf(corpusList, excluded);
    const exact = parseCollectionVersionRef(versionKey);
    return exact === null ? null : { corpusIds: [], versions: [exact] };
  }, [corpusList, excluded, versionKey]);
  const load = useCallback(
    (signal: AbortSignal): Promise<CorpusSearchResult | null> => searched === "" || scope === null
      ? Promise.resolve(null)
      : searchCorpora(projectId, { query: searched, scope, segmentType: null, attached: filter, limit }, signal),
    [projectId, searched, scope, filter, limit],
  );
  const { state: results, reload } = useLoad(load);
  const fuzzy: FuzzySupport = engine.status !== "loaded" ? "unknown" : engine.value.features.includes(FUZZY_FEATURE) ? "available" : "unavailable";
  const corpusName = new Map(corpusList.map((corpus) => [corpus.corpusId, corpus.name]));
  const changeQuery = (next: string) => { setQuery(next); setLimit(HITS_PER_STEP); };
  const changeExcluded = (next: ReadonlySet<string>) => { setExcluded(next); setLimit(HITS_PER_STEP); };
  const changeFilter = (next: AttachedFilter) => { (hostedFilter?.onFilterChange ?? setOwnFilter)(next); setLimit(HITS_PER_STEP); };

  return (
    <div className="space-y-2">
      <SearchQueryField query={query} onQueryChange={changeQuery} fuzzy={fuzzy} label={t("search.corpora.field")} />
      <AttachedFilterControls projectId={projectId} filter={filter} onFilterChange={changeFilter} />
      {!hostedCorpora && versionKey === null && corpusList.length > 1 ? <CorpusChoice corpora={corpusList} excluded={excluded} onExcludedChange={changeExcluded} /> : null}
      {corpora.status === "failed" ? <ErrorNotice error={corpora.error} compact /> : null}
      {scope === null ? <EmptyState size="small">{t("search.corpora.noneTicked")}</EmptyState> : null}
      {results.status === "failed" && isFuzzyRefusal(results.error) ? (
        <StatusMessage tone="warning">{t("search.fuzzyRefused")}</StatusMessage>
      ) : results.status !== "loaded" ? (
        <LoadStatus state={results} loadingLabel={t("search.searching")} onRetry={reload} compact />
      ) : results.value === null ? null : results.value.hits.length === 0 ? (
        <EmptyState size="small">{t("search.noHits")}</EmptyState>
      ) : (
        <>
          <ul className="space-y-1">
            {results.value.hits.map((hit) => (
              <li key={`${hit.document.documentId}@${hit.document.version}`}>
                <button type="button" className="app-card block w-full space-y-0.5 p-2 text-left hover:shadow" onClick={() => { onSelectHit(hit); }}>
                  <span className="flex items-baseline gap-2">
                    <span className="app-title min-w-0 flex-1 truncate text-sm font-semibold">{hit.documentKey}</span>
                    <AttachedStatus forms={hit.attached} />
                    <span className="app-text-muted shrink-0 text-xs">{corpusName.get(hit.corpusVersion.collectionId) ?? hit.corpusVersion.collectionId}</span>
                  </span>
                  <HighlightedSnippet snippet={hit.snippet} />
                </button>
              </li>
            ))}
          </ul>
          {results.value.hits.length >= limit ? (
            <AppButton variant="secondary" size="xs" onClick={() => { setLimit(limit + HITS_PER_STEP); }}>{t("search.showMore")}</AppButton>
          ) : null}
        </>
      )}
    </div>
  );
}
