import React, { useState, useEffect, useCallback, useRef } from "react";
import { IRegestaEntry, RegestType } from "./types/regestTypes";
import { WorkflowDialogState } from "./types/workflowTypes";
import { ThreadTask } from "./threads/types";
import MainContent from "./components/MainContent";
import RecordWorkspace from "./components/RecordWorkspace";
import CorpusWorkspace from "./components/source/CorpusWorkspace";
import ThreadsInbox from "./components/threads/ThreadsInbox";
import PipelinesWorkspace from "./components/pipelines/PipelinesWorkspace";
import { AppView, hasRecordNavigation, parseAppView, appViewUpdates, annotationBatchViewUpdates, legacyGenerationViewUpdates, linkedDocumentViewUpdates, sourceThreadViewUpdates, threadViewUpdates } from "./navigation/appViews";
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

const mockConflicts: Record<string, string[]> = {
  // "110110110": ["regest2", "regest3"],
  // "regest2": ["110110110"],
  // "10300057": ["some_other_id"] 
};
const LOAD_REGESTS_FALLBACK_ERROR = "__app_load_regests_failed__";
const REGESTS_PAGE_SIZE = 20;
const REGEST_DETAILS_CACHE_TTL_MS = 5 * 60 * 1000;
const REGEST_DETAILS_CACHE_MAX_ENTRIES = 300;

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
const isRegestType = (value: string | null): value is RegestType =>
  value === "raw" || value === "annotated" || value === "ontology";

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

const isSortBy = (value: string | null): value is SortBy =>
  value === "id" || value === "created_at" || value === "version";

const parseDialogState = (value: string | null): WorkflowDialogState => {
  if (
    value === "ner-review" ||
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
  onViewerParamsChange: (updates: Record<string, string | null | undefined>) => void;
  splitStorageKey: string;
  onOpenThreads: (documentId: string, create?: boolean, task?: ThreadTask) => void;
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
  onViewerParamsChange,
  splitStorageKey,
  onOpenThreads,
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
          useShortRegestIds={useShortRegestIds}
          onOpenThreads={onOpenThreads}
        />
      }
      right={
        <OntologyViewerPage
          versionFromUrl={versionFromUrl}
          displayModeFromUrl={displayModeFromUrl}
          entityTypeFromUrl={entityTypeFromUrl}
          selectedEntityIriFromUrl={selectedEntityIriFromUrl}
          fileIdFromUrl={fileIdFromUrl}
          onViewerParamsChange={onViewerParamsChange}
        />
      }
    />
  );
}

const AppInner: React.FC = () => {
  const {isAuthenticated, fetchJSON, logout} = useAuth();
  const { activeBranch } = useOntologyBranch();
  const { t } = useTranslation();
  const [searchParams, setSearchParams] = useSearchParams();
  const searchParamsRef = useRef(searchParams);
  const observedSearchRef = useRef(searchParams.toString());
  if (observedSearchRef.current !== searchParams.toString()) {
    observedSearchRef.current = searchParams.toString();
    searchParamsRef.current = searchParams;
  }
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
  
  const [activeType, setActiveType] = useState<RegestType>(() => {
    const params = new URLSearchParams(window.location.search);
    const typeParam = params.get("type");
    return isRegestType(typeParam) ? typeParam : "raw";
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
      const next = new URLSearchParams(searchParamsRef.current);
      Object.entries(updates).forEach(([key, value]) => {
        if (!value) next.delete(key);
        else next.set(key, value);
      });
      if (next.toString() === searchParamsRef.current.toString()) return;
      searchParamsRef.current = next;
      setSearchParamsRef.current(next, { replace: true });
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
  const hasRidInUrl = Boolean(searchParams.get("rid"));
  const showingProfileInApp = location.pathname === "/app/profile";

  const buildMetadataCacheKey = useCallback(
    (type: RegestType, sortBy: SortBy): string =>
      `${activeBranch}::${type}::${sortBy}`,
    [activeBranch]
  );

  const loadRegestsMetadata = useCallback( async (page: number = 1, append: boolean = false) => {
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

      const url = apiUrl(
        withBranchQuery(
          `/api/regests/metadata?regest_type=${activeType}&sort_by=${activeSortBy}&page=${page}&page_size=${REGESTS_PAGE_SIZE}`,
          activeBranch
        )
      );
      const data = await fetchJSON<MetadataResponse>(url);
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
      view: searchParamsRef.current.get("view") === "pipelines" ? "pipelines" : null,
      ontology_display: null,
      ontology_entity_type: null,
      ontology_entity_iri: null,
    });
  }, [activeBranch, updateUrlParams]);

  useEffect(() => {
    if (isAuthenticated && hasRecordNavigation(appView)) {
      loadRegestsMetadata(1);
    }
  }, [activeType, activeSortBy, isAuthenticated, appView, loadRegestsMetadata]);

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
      options?: { forceRefresh?: boolean }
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

        setActiveType((previous) =>
          previous === resolvedEntry.type ? previous : resolvedEntry.type
        );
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
      fallbackEntry?: IRegestaEntry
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

        setActiveType((previous) =>
          previous === resolvedEntry.type ? previous : resolvedEntry.type
        );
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

  const handleSelectRegesta = async (regestaEntry: IRegestaEntry, fromSearch: boolean = false) => {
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
      setActiveType((previous) => (previous === regestaEntry.type ? previous : regestaEntry.type));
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
        regestaEntry
      );
      return;
    }

    await loadLatestRegestById(originalId, regestaEntry);
  };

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
    isAuthenticated: isAuthenticated && hasRecordNavigation(appView),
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
    if (!hasRecordNavigation(appView) || !regestId) {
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
  }, [activeBranch, appView, searchParams, loadLatestRegestById, isAuthenticated]);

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
    if (!selectedRegesta || selectedRegesta.type !== activeType || selectedRegesta.id.includes("_ont_")) {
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

      const invalidateMetadataCaches = (...types: RegestType[]) => {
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

  const applyFilter = (filters: { type: RegestType; sortBy: 'id' | 'created_at' | 'version' }) => {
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
      updateUrlParams({
        ...appViewUpdates(nextView),
        ...(nextView === "threads" && appView === "sources" ? { thread_document: searchParams.get("source_document") } : {}),
        ...((nextView === "ontology" || nextView === "split") ? {
          ontology_display: searchParams.get("ontology_display") || "structured",
          ontology_entity_type: searchParams.get("ontology_entity_type") || "classes",
        } : {}),
      });
    },
    [appView, searchParams, updateUrlParams]
  );

  const handleOpenThread = (documentId: string, threadId: string | null, create = false, task?: ThreadTask) =>
    updateUrlParams(threadViewUpdates(documentId, threadId, create, task));
  const handleOpenSourceThread = (documentId: string, threadId: string | null, create = false) =>
    updateUrlParams(sourceThreadViewUpdates(documentId, threadId, create));
  useEffect(() => {
    const redirect = legacyGenerationViewUpdates(searchParams.get("dialog"),
      searchParams.get("rid") || selectedRegesta?.id.split("_")[0] || null);
    if (redirect) updateUrlParams(redirect);
  }, [searchParams, selectedRegesta, updateUrlParams]);

  if (!isAuthenticated) {
    return <LoginForm />;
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
      activeType={activeType}
      activeSortBy={activeSortBy}
      onApplyFilters={applyFilter}
      onLogout={logout}
      onDataUpdate={handleDataUpdate}
      appView={appView}
      onAppViewChange={handleAppViewChange}
      onOpenAnnotationBatch={() => updateUrlParams(annotationBatchViewUpdates())}
    >
      {showingProfileInApp ? (
        <Profile embedded={true} backPath="/app" />
      ) : appView === "pipelines" ? (
        <PipelinesWorkspace onOpenThread={threadId => updateUrlParams(threadViewUpdates(null, threadId))} />
      ) : loading && hasRecordNavigation(appView) ? (
        <div className="flex min-h-[70vh] items-center justify-center" role="status">{t("app.loadingRegests")}</div>
      ) : error && hasRecordNavigation(appView) ? (
        <div className="flex min-h-[70vh] items-center justify-center" role="alert" style={{ color: "var(--app-danger)" }}>
          {t("app.errorPrefix", { error: error === LOAD_REGESTS_FALLBACK_ERROR ? t("app.loadErrorFallback") : error })}
        </div>
      ) : appView === "threads" ? (
        <ThreadsInbox selectedDocumentId={searchParams.get("thread_document") ?? searchParams.get("source_document") ?? searchParams.get("rid")}
          onOpenDocument={documentId => updateUrlParams(linkedDocumentViewUpdates(documentId))} />
      ) : appView === "sources" ? (
        <CorpusWorkspace selectedDocumentId={searchParams.get("source_document")}
          onSelectDocument={documentId => updateUrlParams({ source_document: documentId })}
          onOpenThread={handleOpenSourceThread} />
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
          onViewerParamsChange={updateUrlParams}
          splitStorageKey={`appSplit:${activeBranch}`}
          onOpenThreads={(documentId, create, task) => handleOpenThread(documentId, null, create, task)}
        />
      ) : appView === "ontology" ? (
        <OntologyViewerPage
          versionFromUrl={ontologyViewerVersionFromUrl}
          displayModeFromUrl={ontologyViewerDisplayFromUrl}
          entityTypeFromUrl={ontologyViewerEntityTypeFromUrl}
          selectedEntityIriFromUrl={ontologyViewerEntityIriFromUrl}
          fileIdFromUrl={ontologyViewerFileIdFromUrl}
          onViewerParamsChange={updateUrlParams}
        />
      ) : (
        <RecordWorkspace
          onOpenThread={handleOpenThread}
          regestaEntry={selectedRegesta}
          onDataUpdate={handleDataUpdate}
          dialogState={dialogStateFromUrl}
          nerReviewVersionFromUrl={dialogNerReviewVersionFromUrl}
          ontologyReviewVersionFromUrl={dialogOntologyReviewVersionFromUrl}
          onDialogStateChange={handleDialogStateChange}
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
