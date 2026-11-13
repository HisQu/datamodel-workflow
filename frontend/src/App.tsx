import React, { useState, useEffect, useCallback, useRef } from "react";
import {
  FulltextScoringOption,
  IRegestaEntry,
  RegestType,
  RegestTypeFilter,
} from "./types/regestTypes";
import { WorkflowDialogState } from "./types/workflowTypes";
import MainContent from "./components/MainContent";
import NavigationDrawer from "./components/Drawer";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import LoginForm from "./components/auth/LoginForm";
import AuthCubeShell from "./components/auth/AuthCubeShell";
import VerifyEmail from "./auth/Verify";
import ForgotPassword from "./auth/ForgotPassword";
import ResetPassword from "./auth/ResetPassword";
import { Routes, Route, useLocation, useSearchParams } from "react-router-dom";
import Profile from "./components/auth/Profile";
import { useTranslation } from "react-i18next";
import { apiUrl } from "./config/api";
import { useGlobalRegestNavigation } from "./hooks/useGlobalRegestNavigation";
import {
  OntologyBranchProvider,
  useOntologyBranch,
} from "./ontologyBranch/OntologyBranchContext";
import { withBranchQuery } from "./ontologyBranch/branchUrls";
import OntologyViewerPage from "./components/ontology/viewer/OntologyViewerPage";
import ResizableSplitPane from "./components/ui/ResizableSplitPane";
import { annotationLabelViewerUpdates } from "./utils/ontologyViewerNavigation";

const mockConflicts: Record<string, string[]> = {
  // "110110110": ["regest2", "regest3"],
  // "regest2": ["110110110"],
  // "10300057": ["some_other_id"] 
};
const LOAD_REGESTS_FALLBACK_ERROR = "__app_load_regests_failed__";
const REGESTS_PAGE_SIZE = 20;
const REGEST_DETAILS_CACHE_TTL_MS = 5 * 60 * 1000;
const REGEST_DETAILS_CACHE_MAX_ENTRIES = 300;

function getRegestOntologyVersion(regestaEntry: IRegestaEntry | null): string {
  return (
    regestaEntry?.regesta.ontology?.version ||
    regestaEntry?.id.match(/_ont_(.+?)_ann_/)?.[1] ||
    ""
  );
}

interface MetadataItem {
  id: string;
  type: 'raw' | 'annotated' | 'ontology';
  version?: string | null;
  linked_annotations?: { version: string }[];
  generation_placeholder?: boolean;
}

interface MetadataResponse {
  items: MetadataItem[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

interface FulltextSearchResult {
  id: string;
  type: RegestType;
  score: number;
}

interface FulltextSearchResponse {
  success: boolean;
  page: number;
  page_size: number;
  total: number;
  has_next?: boolean;
  results: FulltextSearchResult[];
}

interface CachedRegestDetails {
  entry: IRegestaEntry;
  cachedAt: number;
}

interface CachedRegestMetadata {
  entries: IRegestaEntry[];
  page: number;
  hasNext: boolean;
}

type SortBy = 'id' | 'created_at' | 'version';
const isRegestType = (value: string | null): value is RegestTypeFilter =>
  value === "all" || value === "raw" || value === "annotated" || value === "ontology";

type DataUpdateContext =
  | {
      source: "delete";
      regestId?: string;
      version?: string;
      deletedKind: "annotated" | "ontology" | "both";
    }
  | {
      source: "annotation-accept";
      regestId: string;
      version: string;
    };

type AppView = "regest" | "ontology" | "split";

const isSortBy = (value: string | null): value is SortBy =>
  value === "id" || value === "created_at" || value === "version";

const parseAppView = (value: string | null): AppView =>
  value === "ontology" || value === "split" ? value : "regest";

const parseDialogState = (value: string | null): WorkflowDialogState => {
  if (
    value === "ner-generate" ||
    value === "ner-review" ||
    value === "ontology-generate" ||
    value === "ontology-review"
  ) {
    return value;
  }
  return "none";
};

interface AppSplitViewProps {
  regestaEntry: IRegestaEntry | null;
  onDataUpdate: (context?: DataUpdateContext) => Promise<void>;
  dialogState: WorkflowDialogState;
  nerReviewVersionFromUrl: string;
  ontologyReviewVersionFromUrl: string;
  onDialogStateChange: (
    nextState: WorkflowDialogState,
    payload?: { nerVersion?: string; ontologyVersion?: string }
  ) => void;
  versionFromUrl: string;
  displayModeFromUrl: string | null;
  entityTypeFromUrl: string | null;
  selectedEntityIriFromUrl: string | null;
  fileIdFromUrl: string | null;
  annotationLabelFromUrl: string | null;
  noEntitySelectedFromUrl: boolean;
  onViewerParamsChange: (updates: Record<string, string | null | undefined>) => void;
  splitStorageKey: string;
  onAnnotationLabelClick: (label: string) => void;
  useShortRegestIds?: boolean;
}

function AppSplitView({
  regestaEntry,
  onDataUpdate,
  dialogState,
  nerReviewVersionFromUrl,
  ontologyReviewVersionFromUrl,
  onDialogStateChange,
  versionFromUrl,
  displayModeFromUrl,
  entityTypeFromUrl,
  selectedEntityIriFromUrl,
  fileIdFromUrl,
  annotationLabelFromUrl,
  noEntitySelectedFromUrl,
  onViewerParamsChange,
  splitStorageKey,
  onAnnotationLabelClick,
  useShortRegestIds = false,
}: AppSplitViewProps) {
  const { t } = useTranslation();

  return (
    <ResizableSplitPane
      storageKey={splitStorageKey}
      ariaLabel={t("app.resizeRegestOntology")}
      defaultLeftWidth={50}
      minLeftWidth={24}
      maxLeftWidth={76}
      minLeftPaneSize="320px"
      className="py-4"
      rightPaneClassName="border-t border-[var(--app-border)] pt-4 lg:border-t-0 lg:pl-4 lg:pt-0"
      left={
        <MainContent
          regestaEntry={regestaEntry}
          onDataUpdate={onDataUpdate}
          dialogState={dialogState}
          nerReviewVersionFromUrl={nerReviewVersionFromUrl}
          ontologyReviewVersionFromUrl={ontologyReviewVersionFromUrl}
          onDialogStateChange={onDialogStateChange}
          onAnnotationLabelClick={onAnnotationLabelClick}
          useShortRegestIds={useShortRegestIds}
        />
      }
      right={
        <OntologyViewerPage
          versionFromUrl={versionFromUrl}
          displayModeFromUrl={displayModeFromUrl}
          entityTypeFromUrl={entityTypeFromUrl}
          selectedEntityIriFromUrl={selectedEntityIriFromUrl}
          fileIdFromUrl={fileIdFromUrl}
          annotationLabelFromUrl={annotationLabelFromUrl}
          noEntitySelectedFromUrl={noEntitySelectedFromUrl}
          preferredVersionFromRegest={getRegestOntologyVersion(regestaEntry)}
          onViewerParamsChange={onViewerParamsChange}
        />
      }
    />
  );
}

const AppInner: React.FC = () => {
  const { isAuthenticated, fetchJSON, logout } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();
  const [searchParams, setSearchParams] = useSearchParams();
  // Keep updateUrlParams stable so URL sync effects do not replay after every navigation.
  const setSearchParamsRef = useRef(setSearchParams);
  setSearchParamsRef.current = setSearchParams;
  const location = useLocation();

  const [regests, setRegests] = useState<IRegestaEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedRegesta, setSelectedRegesta] = useState<IRegestaEntry | null>(null);
  const [drawerDataUpdateSignal, setDrawerDataUpdateSignal] = useState<{
    sequence: number;
    context?: DataUpdateContext;
  } | null>(null);

  // Pagination state
  const [currentPage, setCurrentPage] = useState(1);
  const [hasNext, setHasNext] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [fulltextSearchResults, setFulltextSearchResults] = useState<IRegestaEntry[] | null>(null);
  const [fulltextSearchPage, setFulltextSearchPage] = useState(1);
  const [fulltextSearchTotal, setFulltextSearchTotal] = useState(0);
  const [fulltextSearchHasNext, setFulltextSearchHasNext] = useState(false);
  const [fulltextSearchLoading, setFulltextSearchLoading] = useState(false);
  const [fulltextSearchLoadingMore, setFulltextSearchLoadingMore] = useState(false);
  const [fulltextSearchOntologyBoxes, setFulltextSearchOntologyBoxes] = useState(false);
  const [fulltextSearchHeaderAnnotationLabels, setFulltextSearchHeaderAnnotationLabels] =
    useState<string[]>([]);
  const [
    fulltextSearchSubentryAnnotationLabels,
    setFulltextSearchSubentryAnnotationLabels,
  ] = useState<string[]>([]);
  const [fulltextSearchSpecificHeaderLabels, setFulltextSearchSpecificHeaderLabels] =
    useState<string[]>([]);
  const [fulltextSearchSpecificHeaderValues, setFulltextSearchSpecificHeaderValues] =
    useState<string[]>([]);
  const [fulltextSearchSpecificSubentryLabels, setFulltextSearchSpecificSubentryLabels] =
    useState<string[]>([]);
  const [fulltextSearchSpecificSubentryValues, setFulltextSearchSpecificSubentryValues] =
    useState<string[]>([]);
  const [fulltextSearchScoringOption, setFulltextSearchScoringOption] =
    useState<FulltextScoringOption>("constant");
  const fulltextSearchRequestSeqRef = useRef(0);
  const fulltextSearchAutoSelectIdRef = useRef<string | null>(null);

  const [activeType, setActiveType] = useState<RegestTypeFilter>(() => {
    const params = new URLSearchParams(window.location.search);
    const typeParam = params.get("type");
    return isRegestType(typeParam) ? typeParam : "all";
  });
  const [activeSortBy, setActiveSortBy] = useState<SortBy>(() => {
    const params = new URLSearchParams(window.location.search);
    const sortParam = params.get("sort");
    return isSortBy(sortParam) ? sortParam : "id";
  });

  const restoredSelectionKeyRef = useRef<string>("");
  const regestDetailsCacheRef = useRef<Map<string, CachedRegestDetails>>(new Map());
  const regestDetailsInFlightRef = useRef<Map<string, Promise<IRegestaEntry | null>>>(
    new Map()
  );
  const regestMetadataCacheRef = useRef<Map<string, CachedRegestMetadata>>(new Map());
  const regestMetadataRequestSeqRef = useRef(0);
  const regestMetadataInitializedRef = useRef(false);
  const activeBranchRef = useRef(activeBranch);

  useEffect(() => {
    activeBranchRef.current = activeBranch;
  }, [activeBranch]);

  const updateUrlParams = useCallback(
    (updates: Record<string, string | null | undefined>) => {
      setSearchParamsRef.current(
        (prev) => {
          const next = new URLSearchParams(prev);
          Object.entries(updates).forEach(([key, value]) => {
            if (!value) {
              next.delete(key);
            } else {
              next.set(key, value);
            }
          });
          return next;
        },
        { replace: true }
      );
    },
    []
  );

  const dialogStateFromUrl = parseDialogState(searchParams.get("dialog"));
  const dialogNerReviewVersionFromUrl = searchParams.get("ner_version") || "";
  const dialogOntologyReviewVersionFromUrl = searchParams.get("ontology_version") || "";
  const appView = parseAppView(searchParams.get("view"));
  const ontologyViewerVersionFromUrl = searchParams.get("ontology_viewer_version") || "";
  const ontologyViewerDisplayFromUrl = searchParams.get("ontology_display");
  const ontologyViewerEntityTypeFromUrl = searchParams.get("ontology_entity_type");
  const ontologyViewerEntityIriFromUrl = searchParams.get("ontology_entity_iri");
  const ontologyViewerFileIdFromUrl = searchParams.get("ontology_file");
  const ontologyAnnotationLabelFromUrl = searchParams.get("ontology_entity_label");
  const ontologyEntityNoneFromUrl = searchParams.get("ontology_entity_none") === "true";
  const hasRidInUrl = Boolean(searchParams.get("rid"));
  const showingProfileInApp = location.pathname === "/app/profile";

  const buildMetadataCacheKey = useCallback(
    (type: RegestTypeFilter, sortBy: SortBy): string =>
      `${activeBranch}::${type}::${sortBy}`,
    [activeBranch]
  );

  const loadFulltextSearchResults = useCallback(
    async (
      query: string,
      page: number = 1,
      append: boolean = false,
      searchOntologyBoxes: boolean = false,
      headerAnnotationLabels: string[] = [],
      subentryAnnotationLabels: string[] = [],
      specificHeaderLabels: string[] = [],
      specificHeaderValues: string[] = [],
      specificSubentryLabels: string[] = [],
      specificSubentryValues: string[] = [],
      scoringOption: FulltextScoringOption = "constant",
      regestType: RegestTypeFilter = activeType
    ) => {
      const requestSeq = ++fulltextSearchRequestSeqRef.current;
      const isFirstPage = page === 1 && !append;
      if (isFirstPage) {
        fulltextSearchAutoSelectIdRef.current = null;
      }

      try {
        if (isFirstPage) {
          setFulltextSearchLoading(true);
        } else {
          setFulltextSearchLoadingMore(true);
        }

        const hasAnnotationLabels =
          headerAnnotationLabels.length > 0 ||
          subentryAnnotationLabels.length > 0 ||
          specificHeaderLabels.length > 0 ||
          specificSubentryLabels.length > 0;
        const endpoint = searchOntologyBoxes
          ? `/api/get/fulltextontology/${encodeURIComponent(query)}`
          : hasAnnotationLabels
            ? query.trim()
              ? `/api/regests/fulltext-with-annotation/${encodeURIComponent(query)}`
              : "/api/regests/fulltext-with-annotation"
            : `/api/regests/fulltext/${encodeURIComponent(query)}`;
        const baseUrl = apiUrl(withBranchQuery(endpoint, activeBranch));
        const url = new URL(baseUrl);
        url.searchParams.set("page", String(page));
        url.searchParams.set("page_size", String(REGESTS_PAGE_SIZE));
        url.searchParams.set("scoring_option", scoringOption);
        if (hasAnnotationLabels) {
          headerAnnotationLabels.forEach((label) =>
            url.searchParams.append("header_annotation_labels", label)
          );
          subentryAnnotationLabels.forEach((label) =>
            url.searchParams.append("subentry_annotation_labels", label)
          );
          specificHeaderLabels.forEach((label) =>
            url.searchParams.append("specific_header_labels", label)
          );
          specificHeaderValues.forEach((value) =>
            url.searchParams.append("specific_header_values", value)
          );
          specificSubentryLabels.forEach((label) =>
            url.searchParams.append("specific_subentry_labels", label)
          );
          specificSubentryValues.forEach((value) =>
            url.searchParams.append("specific_subentry_values", value)
          );
        }
        if (!searchOntologyBoxes && regestType !== "all") {
          url.searchParams.set("regest_type", regestType);
        }
        if (page > 1 && fulltextSearchTotal > 0) {
          url.searchParams.set("known_total", String(fulltextSearchTotal));
        }

        const data = await fetchJSON<FulltextSearchResponse>(url.toString());
        if (requestSeq !== fulltextSearchRequestSeqRef.current) {
          return;
        }
        if (
          isFirstPage &&
          hasAnnotationLabels &&
          data.results.length === 0
        ) {
          throw new Error("No regests matched the selected annotation labels.");
        }

        const loadingLabel = t("common.loading");
        const sortedResults = [...data.results].sort(
          (left, right) => right.score - left.score
        );
        const nextEntries: IRegestaEntry[] = sortedResults.map((result) => ({
          id: result.id,
          type: result.type,
          regesta: {
            full_text: loadingLabel,
            header: { text: loadingLabel, entities: [] },
            subentries: {},
            regest_type: result.type,
            competency_questions: [],
          },
          hasConflicts: !!mockConflicts[result.id],
        }));
        const existingEntries = append ? (fulltextSearchResults || []) : [];
        const combinedEntries = [...existingEntries, ...nextEntries];
        const dedupedEntries = combinedEntries.filter(
          (entry, index, entries) =>
            entries.findIndex((candidate) => candidate.id === entry.id) === index
        );

        if (isFirstPage) {
          fulltextSearchAutoSelectIdRef.current = nextEntries[0]?.id ?? null;
        }
        setFulltextSearchResults(dedupedEntries);
        setFulltextSearchPage(data.page);
        setFulltextSearchTotal(data.total);
        setFulltextSearchHasNext(
          data.has_next ?? data.page * data.page_size < data.total
        );
      } catch (err) {
        if (requestSeq === fulltextSearchRequestSeqRef.current) {
          console.error("Error fetching fulltext search results:", err);
          if (isFirstPage) {
            throw err;
          }
        }
      } finally {
        if (requestSeq === fulltextSearchRequestSeqRef.current) {
          setFulltextSearchLoading(false);
          setFulltextSearchLoadingMore(false);
        }
      }
    },
    [activeBranch, activeType, fetchJSON, fulltextSearchResults, fulltextSearchTotal, t]
  );

  const clearFulltextSearch = useCallback(() => {
    fulltextSearchRequestSeqRef.current += 1;
    setFulltextSearchResults(null);
    setFulltextSearchPage(1);
    setFulltextSearchTotal(0);
    setFulltextSearchHasNext(false);
    setFulltextSearchLoading(false);
    setFulltextSearchLoadingMore(false);
    setFulltextSearchOntologyBoxes(false);
    setFulltextSearchHeaderAnnotationLabels([]);
    setFulltextSearchSubentryAnnotationLabels([]);
    setFulltextSearchSpecificHeaderLabels([]);
    setFulltextSearchSpecificHeaderValues([]);
    setFulltextSearchSpecificSubentryLabels([]);
    setFulltextSearchSpecificSubentryValues([]);
    setFulltextSearchScoringOption("constant");
  }, []);

  const handleFulltextSearch = useCallback(
    async (
      query: string,
      searchOntologyBoxes: boolean = false,
      headerAnnotationLabels: string[] = [],
      subentryAnnotationLabels: string[] = [],
      specificHeaderLabels: string[] = [],
      specificHeaderValues: string[] = [],
      specificSubentryLabels: string[] = [],
      specificSubentryValues: string[] = [],
      scoringOption: FulltextScoringOption = "constant",
      regestType: RegestTypeFilter = activeType
    ) => {
      clearFulltextSearch();
      setFulltextSearchOntologyBoxes(searchOntologyBoxes);
      setFulltextSearchHeaderAnnotationLabels(headerAnnotationLabels);
      setFulltextSearchSubentryAnnotationLabels(subentryAnnotationLabels);
      setFulltextSearchSpecificHeaderLabels(specificHeaderLabels);
      setFulltextSearchSpecificHeaderValues(specificHeaderValues);
      setFulltextSearchSpecificSubentryLabels(specificSubentryLabels);
      setFulltextSearchSpecificSubentryValues(specificSubentryValues);
      setFulltextSearchScoringOption(scoringOption);
      await loadFulltextSearchResults(
        query,
        1,
        false,
        searchOntologyBoxes,
        headerAnnotationLabels,
        subentryAnnotationLabels,
        specificHeaderLabels,
        specificHeaderValues,
        specificSubentryLabels,
        specificSubentryValues,
        scoringOption,
        regestType
      );
    },
    [activeType, clearFulltextSearch, loadFulltextSearchResults]
  );

  const loadMoreFulltextSearchResults = useCallback(
    (query: string) => {
      if (fulltextSearchHasNext && !fulltextSearchLoadingMore) {
        void loadFulltextSearchResults(
          query,
          fulltextSearchPage + 1,
          true,
          fulltextSearchOntologyBoxes,
          fulltextSearchHeaderAnnotationLabels,
          fulltextSearchSubentryAnnotationLabels,
          fulltextSearchSpecificHeaderLabels,
          fulltextSearchSpecificHeaderValues,
          fulltextSearchSpecificSubentryLabels,
          fulltextSearchSpecificSubentryValues,
          fulltextSearchScoringOption
        );
      }
    },
    [
      fulltextSearchHasNext,
      fulltextSearchLoadingMore,
      fulltextSearchPage,
      fulltextSearchOntologyBoxes,
      fulltextSearchHeaderAnnotationLabels,
      fulltextSearchSubentryAnnotationLabels,
      fulltextSearchSpecificHeaderLabels,
      fulltextSearchSpecificHeaderValues,
      fulltextSearchSpecificSubentryLabels,
      fulltextSearchSpecificSubentryValues,
      fulltextSearchScoringOption,
      loadFulltextSearchResults,
    ]
  );

  const loadRegestsMetadata = useCallback(async (page: number = 1, append: boolean = false) => {
    const requestSeq = ++regestMetadataRequestSeqRef.current;
    const isFirstPage = page === 1 && !append;
    const cacheKey = buildMetadataCacheKey(activeType, activeSortBy);
    const cachedMetadata = regestMetadataCacheRef.current.get(cacheKey);
    const shouldShowBlockingLoader =
      isFirstPage && !regestMetadataInitializedRef.current && !cachedMetadata;

    try {
      if (isFirstPage) {
        if (cachedMetadata) {
          setRegests(cachedMetadata.entries);
          setCurrentPage(cachedMetadata.page);
          setHasNext(cachedMetadata.hasNext);
          setError(null);
        }
        if (shouldShowBlockingLoader) {
          setLoading(true);
        } else {
          setLoading(false);
        }
      } else {
        setLoadingMore(true);
      }

      const baseUrl = withBranchQuery(
        "/api/regests/metadata",
        activeBranch
      );
      const url = new URL(apiUrl(baseUrl));
      url.searchParams.set("sort_by", activeSortBy);
      url.searchParams.set("page", String(page));
      url.searchParams.set("page_size", String(REGESTS_PAGE_SIZE));
      if (activeType !== "all") {
        url.searchParams.set("regest_type", activeType);
      }
      const data = await fetchJSON<MetadataResponse>(url.toString());
      if (requestSeq !== regestMetadataRequestSeqRef.current) {
        return;
      }

      // Transform metadata into IRegestaEntry format
      const transformedRegests: IRegestaEntry[] = data.items.map((item) => {
        // unique key for each version
        const entryId = item.version ? `${item.id}_v${item.version}` : `${item.id}`;
        const loadingLabel = t("common.loading");

        return {
          id: entryId,
          type: item.type as RegestType,
          regesta: {
            // Minimal data since content will be loaded on demand
            full_text: loadingLabel,
            header: { text: loadingLabel, entities: [] },
            subentries: {},
            regest_type: item.type,
            generation_placeholder: item.type === "ontology" ? false : Boolean(item.generation_placeholder),
            // Add version info if it exists
            ...(item.version && item.type === 'ontology' && {
              ontology: {
                version: item.version,
                explanation: loadingLabel,
                tbox: loadingLabel,
                abox: loadingLabel,
                annotation_versions: item.linked_annotations?.map(ann => ann.version) || [],
                generation_placeholder: Boolean(item.generation_placeholder)
              }
            }),
            ...(item.version && item.type === 'annotated' && {
              annotation_guideline_delta: {
                version: item.version,
                changes_summary: `Annotation version ${item.version}`
              }
            })
          },
          hasConflicts: !!mockConflicts[item.id],
        };
      });

      const existingEntries = append
        ? (regestMetadataCacheRef.current.get(cacheKey)?.entries || [])
        : [];
      const combinedEntries = append
        ? [...existingEntries, ...transformedRegests]
        : transformedRegests;
      const dedupedEntries = combinedEntries.filter(
        (entry, index, arr) => arr.findIndex((candidate) => candidate.id === entry.id) === index
      );

      setRegests(dedupedEntries);
      setCurrentPage(data.page);
      setHasNext(data.has_next);
      setError(null);

      regestMetadataCacheRef.current.set(cacheKey, {
        entries: dedupedEntries,
        page: data.page,
        hasNext: data.has_next,
      });

    } catch (err) {
      if (requestSeq !== regestMetadataRequestSeqRef.current) {
        return;
      }
      if (!cachedMetadata) {
        setError(err instanceof Error ? err.message : LOAD_REGESTS_FALLBACK_ERROR);
      }
      console.error('Error fetching regests metadata:', err);
    } finally {
      if (requestSeq === regestMetadataRequestSeqRef.current) {
        regestMetadataInitializedRef.current = true;
        if (isFirstPage) {
          setLoading(false);
        }
        setLoadingMore(false);
      }
    }
  }, [activeBranch, activeType, activeSortBy, buildMetadataCacheKey, fetchJSON, t]);

  const previousBranchRef = useRef(activeBranch);
  useEffect(() => {
    if (previousBranchRef.current === activeBranch) {
      return;
    }
    previousBranchRef.current = activeBranch;
    regestMetadataRequestSeqRef.current += 1;
    regestDetailsCacheRef.current.clear();
    regestDetailsInFlightRef.current.clear();
    regestMetadataCacheRef.current.clear();
    regestMetadataInitializedRef.current = false;
    clearFulltextSearch();
    restoredSelectionKeyRef.current = "";
    setSelectedRegesta(null);
    setRegests([]);
    setCurrentPage(1);
    setHasNext(false);
    updateUrlParams({
      rid: null,
      sel_type: null,
      version: null,
      ann_version: null,
      dialog: null,
      ner_version: null,
      ontology_version: null,
      ontology_viewer_version: null,
      ontology_file: null,
      view: null,
      ontology_display: null,
      ontology_entity_type: null,
      ontology_entity_iri: null,
    });
  }, [activeBranch, clearFulltextSearch, updateUrlParams]);

  useEffect(() => {
    if (isAuthenticated) {
      loadRegestsMetadata(1);
    }
  }, [activeType, activeSortBy, isAuthenticated, loadRegestsMetadata]);

  useEffect(() => {
    const typeFromUrl = searchParams.get("type");
    const sortFromUrl = searchParams.get("sort");

    if (isRegestType(typeFromUrl)) {
      setActiveType((prev) => (prev === typeFromUrl ? prev : typeFromUrl));
    }
    if (isSortBy(sortFromUrl)) {
      setActiveSortBy((prev) => (prev === sortFromUrl ? prev : sortFromUrl));
    }
  }, [searchParams]);

  useEffect(() => {
    updateUrlParams({
      type: activeType,
      sort: activeSortBy,
    });
  }, [activeType, activeSortBy, updateUrlParams]);

  const loadMoreRegests = () => {
    if (hasNext && !loadingMore) {
      loadRegestsMetadata(currentPage + 1, true);
    }
  };

  const getCachedRegestEntry = useCallback((regestId: string): IRegestaEntry | null => {
    const cacheKey = `${activeBranch}::${regestId}`;
    const cached = regestDetailsCacheRef.current.get(cacheKey);
    if (!cached) {
      return null;
    }
    if (Date.now() - cached.cachedAt > REGEST_DETAILS_CACHE_TTL_MS) {
      regestDetailsCacheRef.current.delete(cacheKey);
      return null;
    }
    // Refresh insertion order for a simple LRU behavior.
    regestDetailsCacheRef.current.delete(cacheKey);
    regestDetailsCacheRef.current.set(cacheKey, cached);
    return cached.entry;
  }, [activeBranch]);

  const setCachedRegestEntry = useCallback((regestId: string, entry: IRegestaEntry) => {
    const cacheKey = `${activeBranch}::${regestId}`;
    regestDetailsCacheRef.current.delete(cacheKey);
    regestDetailsCacheRef.current.set(cacheKey, {
      entry,
      cachedAt: Date.now(),
    });

    while (regestDetailsCacheRef.current.size > REGEST_DETAILS_CACHE_MAX_ENTRIES) {
      const oldestKey = regestDetailsCacheRef.current.keys().next().value;
      if (!oldestKey) {
        break;
      }
      regestDetailsCacheRef.current.delete(oldestKey);
    }
  }, [activeBranch]);

  const fetchLatestRegestEntryById = useCallback(
    async (
      regestId: string,
      options?: { forceRefresh?: boolean }
    ): Promise<IRegestaEntry | null> => {
      const forceRefresh = Boolean(options?.forceRefresh);
      if (!forceRefresh) {
        const cachedEntry = getCachedRegestEntry(regestId);
        if (cachedEntry) {
          return cachedEntry;
        }
      }

      const cacheKey = `${activeBranch}::${regestId}`;
      const inFlight = regestDetailsInFlightRef.current.get(cacheKey);
      if (inFlight) {
        return inFlight;
      }

      const requestPromise = (async () => {
        const apiURL = apiUrl(
          withBranchQuery(`/api/regest/${regestId}`, activeBranch)
        );
        const data = await fetchJSON<any>(apiURL);
        if (activeBranchRef.current !== activeBranch) {
          return null;
        }
        if (!data?.success || !data?.data) {
          return null;
        }

        const resolvedType: RegestType =
          data.type === "raw" || data.type === "annotated" || data.type === "ontology"
            ? data.type
            : "raw";
        const resolvedVersion =
          resolvedType === "ontology"
            ? data.data.ontology?.version
            : resolvedType === "annotated"
              ? data.data.annotation_guideline_delta?.version
              : undefined;

        const resolvedEntry: IRegestaEntry = {
          id: resolvedVersion ? `${regestId}_v${resolvedVersion}` : regestId,
          type: resolvedType,
          regesta: {
            ...data.data,
            regest_type: resolvedType,
            competency_questions: data.data.competency_questions || [],
          },
          hasConflicts: !!mockConflicts[regestId],
        };

        setCachedRegestEntry(regestId, resolvedEntry);
        return resolvedEntry;
      })().finally(() => {
        regestDetailsInFlightRef.current.delete(cacheKey);
      });

      regestDetailsInFlightRef.current.set(cacheKey, requestPromise);
      return requestPromise;
    },
    [activeBranch, fetchJSON, getCachedRegestEntry, setCachedRegestEntry]
  );

  const prefetchLatestRegestById = useCallback(
    (regestId: string) => {
      void fetchLatestRegestEntryById(regestId).catch(() => undefined);
    },
    [fetchLatestRegestEntryById]
  );

  const loadLatestRegestById = useCallback(
    async (
      regestId: string,
      fallbackEntry?: IRegestaEntry,
      options?: { forceRefresh?: boolean; preserveActiveType?: boolean }
    ): Promise<IRegestaEntry | null> => {
      try {
        const resolvedEntry = await fetchLatestRegestEntryById(regestId, options);
        if (!resolvedEntry) {
          if (fallbackEntry) {
            setSelectedRegesta(fallbackEntry);
            return fallbackEntry;
          }
          return null;
        }

        if (!options?.preserveActiveType) {
          setActiveType((previous) =>
            previous === resolvedEntry.type ? previous : resolvedEntry.type
          );
        }
        setSelectedRegesta(resolvedEntry);
        return resolvedEntry;
      } catch (err) {
        console.error("Error loading latest regest data:", err);
        if (fallbackEntry) {
          setSelectedRegesta(fallbackEntry);
          return fallbackEntry;
        }
        return null;
      }
    },
    [fetchLatestRegestEntryById]
  );

  const loadVersionedRegestById = useCallback(
    async (
      regestId: string,
      regestType: Extract<RegestType, "annotated" | "ontology">,
      version: string,
      fallbackEntry?: IRegestaEntry,
      options?: { preserveActiveType?: boolean }
    ): Promise<IRegestaEntry | null> => {
      try {
        const apiURL = apiUrl(
          withBranchQuery(
            `/api/regest/${regestId}/${version}?regest_type=${encodeURIComponent(regestType)}`,
            activeBranch
          )
        );
        const data = await fetchJSON<any>(apiURL);
        if (activeBranchRef.current !== activeBranch) {
          return null;
        }
        if (!data?.success || !data?.data) {
          if (fallbackEntry) {
            setSelectedRegesta(fallbackEntry);
            return fallbackEntry;
          }
          return null;
        }

        const resolvedType: RegestType =
          data.type === "raw" || data.type === "annotated" || data.type === "ontology"
            ? data.type
            : regestType;
        const resolvedVersion =
          resolvedType === "ontology"
            ? data.data.ontology?.version
            : resolvedType === "annotated"
              ? data.data.annotation_guideline_delta?.version
              : undefined;

        const resolvedEntry: IRegestaEntry = {
          id: resolvedVersion ? `${regestId}_v${resolvedVersion}` : regestId,
          type: resolvedType,
          regesta: {
            ...data.data,
            regest_type: resolvedType,
            competency_questions: data.data.competency_questions || [],
          },
          hasConflicts: !!mockConflicts[regestId],
        };

        if (!options?.preserveActiveType) {
          setActiveType((previous) =>
            previous === resolvedEntry.type ? previous : resolvedEntry.type
          );
        }
        setSelectedRegesta(resolvedEntry);
        return resolvedEntry;
      } catch (err) {
        console.error("Error loading versioned regest data:", err);
        if (fallbackEntry) {
          setSelectedRegesta(fallbackEntry);
          return fallbackEntry;
        }
        return null;
      }
    },
    [activeBranch, fetchJSON]
  );

  const handleSelectRegesta = useCallback(async (
    regestaEntry: IRegestaEntry,
    fromSearch: boolean = false,
    preserveActiveType: boolean = false
  ) => {
    fulltextSearchAutoSelectIdRef.current = null;
    const originalId = regestaEntry.id.split('_')[0];
    restoredSelectionKeyRef.current = `${activeBranch}::${originalId}`;
    const selectionUrlUpdates: Record<string, string | null> = {
      dialog: null,
      ner_version: null,
      ontology_version: null,
      rid: originalId,
    };

    if (appView === "ontology") {
      selectionUrlUpdates.view = null;
    }

    // Selecting a different regest should not keep an active workflow dialog from the previous one.
    updateUrlParams(selectionUrlUpdates);

    if (fromSearch) {
      if (!preserveActiveType) {
        setActiveType((previous) =>
          previous === regestaEntry.type ? previous : regestaEntry.type
        );
      }
      setSelectedRegesta(regestaEntry);
      return;
    }

    const selectedVersion =
      regestaEntry.type === "ontology"
        ? regestaEntry.regesta.ontology?.version
        : regestaEntry.type === "annotated"
          ? regestaEntry.regesta.annotation_guideline_delta?.version
          : undefined;

    if (
      selectedVersion &&
      (regestaEntry.type === "ontology" || regestaEntry.type === "annotated")
    ) {
      await loadVersionedRegestById(
        originalId,
        regestaEntry.type,
        selectedVersion,
        regestaEntry,
        { preserveActiveType }
      );
      return;
    }

    await loadLatestRegestById(originalId, regestaEntry, { preserveActiveType });
  }, [activeBranch, appView, loadLatestRegestById, loadVersionedRegestById, updateUrlParams]);

  useEffect(() => {
    if (fulltextSearchLoading || fulltextSearchPage !== 1) {
      return;
    }

    const pendingId = fulltextSearchAutoSelectIdRef.current;
    if (!pendingId) {
      return;
    }

    const firstResult = fulltextSearchResults?.find((entry) => entry.id === pendingId);
    fulltextSearchAutoSelectIdRef.current = null;
    if (firstResult) {
      void handleSelectRegesta(firstResult, false, true);
    }
  }, [fulltextSearchLoading, fulltextSearchPage, fulltextSearchResults, handleSelectRegesta]);

  const {
    hasPreviousRegest,
    hasNextRegest,
    navigationBusy,
    selectRandomRegest: handleSelectRandomRegest,
    selectPreviousRegest: handleSelectPreviousRegest,
    selectNextRegest: handleSelectNextRegest,
  } = useGlobalRegestNavigation({
    activeType,
    selectedRegesta,
    isAuthenticated,
    fetchJSON,
    loadLatestRegestById: (regestId: string) => fetchLatestRegestEntryById(regestId),
    prefetchLatestRegestById,
    setActiveType,
    setSelectedRegesta,
    clearSelectionRestore: () => {
      restoredSelectionKeyRef.current = "";
    },
    updateUrlParams,
    branch: activeBranch,
  });

  useEffect(() => {
    const regestId = searchParams.get("rid");
    if (!regestId) {
      return;
    }

    const selectionKey = `${activeBranch}::${regestId}`;

    if (restoredSelectionKeyRef.current === selectionKey) {
      return;
    }

    const restoreSelectedRegest = async () => {
      try {
        restoredSelectionKeyRef.current = selectionKey;
        await loadLatestRegestById(regestId);
      } catch (err) {
        console.error("Error restoring selected regest from URL:", err);
      }
    };

    if (isAuthenticated) {
      restoreSelectedRegest();
    }
  }, [activeBranch, searchParams, loadLatestRegestById, isAuthenticated]);

  useEffect(() => {
    if (!selectedRegesta) {
      if (hasRidInUrl) {
        return;
      }
      updateUrlParams({
        rid: null,
        sel_type: null,
        version: null,
        ann_version: null,
      });
      return;
    }

    const originalId = selectedRegesta.id.split("_")[0];
    const selectionKey = `${activeBranch}::${originalId}`;
    restoredSelectionKeyRef.current = selectionKey;

    updateUrlParams({
      rid: originalId,
      sel_type: null,
      version: null,
      ann_version: null,
    });
  }, [activeBranch, selectedRegesta, hasRidInUrl, updateUrlParams]);

  useEffect(() => {
    if (
      !selectedRegesta ||
      (activeType !== "all" && selectedRegesta.type !== activeType) ||
      selectedRegesta.id.includes("_ont_")
    ) {
      return;
    }

    setRegests((previous) => {
      if (previous.some((entry) => entry.id === selectedRegesta.id)) {
        return previous;
      }
      const nextEntries = [selectedRegesta, ...previous];
      const cacheKey = buildMetadataCacheKey(activeType, activeSortBy);
      const existingCache = regestMetadataCacheRef.current.get(cacheKey);
      if (existingCache) {
        regestMetadataCacheRef.current.set(cacheKey, {
          ...existingCache,
          entries: nextEntries,
        });
      }
      return nextEntries;
    });
  }, [activeSortBy, activeType, buildMetadataCacheKey, selectedRegesta]);

  const refreshCurrentRegest = useCallback(async () => {
    if (!selectedRegesta) return;

    const originalId = selectedRegesta.id.split('_')[0];
    await loadLatestRegestById(originalId, selectedRegesta, { forceRefresh: true });
  }, [selectedRegesta, loadLatestRegestById]);

  const refreshDrawerList = useCallback(async () => {
    // Invalidate only current drawer view cache (type + sort)
    const cacheKey = buildMetadataCacheKey(activeType, activeSortBy);
    regestMetadataCacheRef.current.delete(cacheKey);
    await loadRegestsMetadata(1, false);
  }, [activeType, activeSortBy, buildMetadataCacheKey, loadRegestsMetadata]);

  const handleDataUpdate = useCallback(
    async (context?: DataUpdateContext) => {
      setDrawerDataUpdateSignal((previous) => ({
        sequence: (previous?.sequence || 0) + 1,
        context,
      }));

      const invalidateRegestCaches = (regestId?: string) => {
        if (!regestId) {
          return;
        }
        regestDetailsCacheRef.current.delete(`${activeBranch}::${regestId}`);
        regestDetailsInFlightRef.current.delete(`${activeBranch}::${regestId}`);
      };

      const invalidateMetadataCaches = (...types: RegestTypeFilter[]) => {
        types.forEach((type) => {
          regestMetadataCacheRef.current.delete(buildMetadataCacheKey(type, activeSortBy));
        });
      };

      if (context?.source === "annotation-accept") {
        const nextType: RegestType = "annotated";
        invalidateRegestCaches(context.regestId);
        invalidateMetadataCaches("raw", "annotated");

        setActiveType(nextType);
        updateUrlParams({
          type: nextType,
          rid: context.regestId,
          version: null,
          ann_version: null,
          dialog: null,
          ner_version: null,
          ontology_version: null,
        });

        await loadVersionedRegestById(
          context.regestId,
          nextType,
          context.version,
          selectedRegesta || undefined
        );

        if (activeType === nextType) {
          await loadRegestsMetadata(1, false);
        }
        return;
      }

      if (context?.source === "delete") {
        const nextType: RegestType =
          context.deletedKind === "ontology" ? "annotated" : "raw";
        const targetRegestId = context.regestId || selectedRegesta?.id.split("_")[0];

        invalidateRegestCaches(targetRegestId);
        invalidateMetadataCaches(activeType, nextType, "annotated", "ontology");

        // Clear stale list while fallback filter fetches fresh metadata.
        setRegests([]);
        setCurrentPage(1);
        setHasNext(false);
        setLoading(true);

        // Move filter type first; URL sync effect will update ?type=...
        setActiveType(nextType);

        restoredSelectionKeyRef.current = "";
        updateUrlParams({
          type: nextType,
          rid: targetRegestId || null,
          sel_type: null,
          version: null,
          ann_version: null,
          dialog: null,
          ner_version: null,
          ontology_version: null,
        });

        if (targetRegestId) {
          await loadLatestRegestById(targetRegestId, undefined, { forceRefresh: true });
        } else {
          setSelectedRegesta(null);
        }
        return;
      }

      await refreshDrawerList();
      await Promise.all([refreshCurrentRegest(), refreshDrawerList()]);
    },
    [
      activeSortBy,
      activeType,
      activeBranch,
      buildMetadataCacheKey,
      loadRegestsMetadata,
      refreshCurrentRegest,
      refreshDrawerList,
      loadLatestRegestById,
      loadVersionedRegestById,
      selectedRegesta,
      updateUrlParams,
    ]
  );

  const applyFilter = (filters: { type: RegestTypeFilter; sortBy: 'id' | 'created_at' | 'version' }) => {
    setActiveType(filters.type);
    setActiveSortBy(filters.sortBy);

    // Keep URL filter params in sync immediately to avoid URL->state race
    // where stale `type=raw` can overwrite a freshly selected filter.
    updateUrlParams({
      type: filters.type,
      sort: filters.sortBy,
    });
  };

  const handleDialogStateChange = useCallback(
    (
      nextState: WorkflowDialogState,
      payload?: { nerVersion?: string; ontologyVersion?: string }
    ) => {
      if (nextState === "ner-review") {
        updateUrlParams({
          dialog: nextState,
          ner_version: payload?.nerVersion || null,
          ontology_version: null,
        });
        return;
      }

      if (nextState === "ontology-review") {
        updateUrlParams({
          dialog: nextState,
          ontology_version: payload?.ontologyVersion || null,
          ner_version: null,
        });
        return;
      }

      if (nextState === "none") {
        updateUrlParams({
          dialog: null,
          ner_version: null,
          ontology_version: null,
        });
        return;
      }

      updateUrlParams({
        dialog: nextState,
        ner_version: null,
        ontology_version: null,
      });
    },
    [updateUrlParams]
  );

  const handleAppViewChange = useCallback(
    (nextView: AppView) => {
      if (nextView === "regest") {
        updateUrlParams({
          view: null,
          dialog: null,
        });
        return;
      }

      updateUrlParams({
        view: nextView,
        ontology_viewer_version: searchParams.get("ontology_viewer_version") || null,
        ontology_display: searchParams.get("ontology_display") || "structured",
        ontology_entity_type: searchParams.get("ontology_entity_type") || "classes",
        dialog: null,
        ner_version: null,
      });
    },
    [searchParams, updateUrlParams]
  );

  const handleAnnotationLabelClick = useCallback(
    (label: string) => {
      updateUrlParams(annotationLabelViewerUpdates(label, appView === "split"));
    },
    [appView, updateUrlParams]
  );

  if (!isAuthenticated) {
    return <LoginForm />;
  }


  if (loading) {
    return <div className="app-main flex h-screen items-center justify-center">
      <div className="app-text-muted text-lg">{t("app.loadingRegests")}</div>
    </div>;
  }

  if (error) {
    const translatedError =
      error === LOAD_REGESTS_FALLBACK_ERROR ? t("app.loadErrorFallback") : error;
    return <div className="app-main flex h-screen items-center justify-center">
      <div className="text-lg" style={{ color: "var(--app-danger)" }}>
        {t("app.errorPrefix", { error: translatedError })}
      </div>
    </div>;
  }

  return (
    <NavigationDrawer
      regestaList={regests}
      selectedRegestaId={selectedRegesta?.id || null}
      onSelectRegesta={handleSelectRegesta}
      onSelectRandomRegest={handleSelectRandomRegest}
      hasPreviousRegest={hasPreviousRegest}
      hasNextRegest={hasNextRegest}
      navigationBusy={navigationBusy}
      onSelectPreviousRegest={handleSelectPreviousRegest}
      onSelectNextRegest={handleSelectNextRegest}
      dataUpdateSignal={drawerDataUpdateSignal}
      onLoadMore={loadMoreRegests}
      hasMore={hasNext}
      loadingMore={loadingMore}
      fulltextSearchResults={fulltextSearchResults}
      fulltextSearchLoading={fulltextSearchLoading}
      fulltextSearchLoadingMore={fulltextSearchLoadingMore}
      fulltextSearchHasNext={fulltextSearchHasNext}
      onFulltextSearch={handleFulltextSearch}
      onLoadMoreFulltextSearchResults={loadMoreFulltextSearchResults}
      onClearFulltextSearch={clearFulltextSearch}
      activeType={activeType}
      activeSortBy={activeSortBy}
      onApplyFilters={applyFilter}
      onLogout={logout}
      onDataUpdate={handleDataUpdate}
      appView={appView}
      onAppViewChange={handleAppViewChange}
    >
      {showingProfileInApp ? (
        <Profile embedded={true} backPath="/app" />
      ) : appView === "split" ? (
        <AppSplitView
          regestaEntry={selectedRegesta}
          onDataUpdate={handleDataUpdate}
          dialogState={dialogStateFromUrl}
          nerReviewVersionFromUrl={dialogNerReviewVersionFromUrl}
          ontologyReviewVersionFromUrl={dialogOntologyReviewVersionFromUrl}
          onDialogStateChange={handleDialogStateChange}
          versionFromUrl={ontologyViewerVersionFromUrl}
          displayModeFromUrl={ontologyViewerDisplayFromUrl}
          entityTypeFromUrl={ontologyViewerEntityTypeFromUrl}
          selectedEntityIriFromUrl={ontologyViewerEntityIriFromUrl}
          fileIdFromUrl={ontologyViewerFileIdFromUrl}
          annotationLabelFromUrl={ontologyAnnotationLabelFromUrl}
          noEntitySelectedFromUrl={ontologyEntityNoneFromUrl}
          onViewerParamsChange={updateUrlParams}
          splitStorageKey={`appSplit:${activeBranch}`}
          onAnnotationLabelClick={handleAnnotationLabelClick}
        />
      ) : appView === "ontology" ? (
        <OntologyViewerPage
          versionFromUrl={ontologyViewerVersionFromUrl}
          displayModeFromUrl={ontologyViewerDisplayFromUrl}
          entityTypeFromUrl={ontologyViewerEntityTypeFromUrl}
          selectedEntityIriFromUrl={ontologyViewerEntityIriFromUrl}
          fileIdFromUrl={ontologyViewerFileIdFromUrl}
          annotationLabelFromUrl={ontologyAnnotationLabelFromUrl}
          noEntitySelectedFromUrl={ontologyEntityNoneFromUrl}
          onViewerParamsChange={updateUrlParams}
        />
      ) : (
        <MainContent
          regestaEntry={selectedRegesta}
          onDataUpdate={handleDataUpdate}
          dialogState={dialogStateFromUrl}
          nerReviewVersionFromUrl={dialogNerReviewVersionFromUrl}
          ontologyReviewVersionFromUrl={dialogOntologyReviewVersionFromUrl}
          onDialogStateChange={handleDialogStateChange}
          onAnnotationLabelClick={handleAnnotationLabelClick}
        />
      )}
    </NavigationDrawer>
  );
};

const App: React.FC = () => (
  <AuthProvider>
    <Routes>
      <Route path="/" element={<AuthCubeShell />} />
      <Route path="/login" element={<AuthCubeShell />} />
      <Route path="/verify" element={<VerifyEmail />} />
      <Route path="/forgot" element={<ForgotPassword />} />
      <Route path="/reset" element={<ResetPassword />} />
      <Route path="/profile" element={<Profile />} />
      <Route
        path="/app/*"
        element={
          <OntologyBranchProvider>
            <AppInner />
          </OntologyBranchProvider>
        }
      />
    </Routes>
  </AuthProvider>
);

export default App;
