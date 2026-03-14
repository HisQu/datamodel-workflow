import React, { useState, useEffect, useCallback, useRef } from "react";
import { IRegestaEntry, RegestType } from "./types/regestTypes";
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

const mockConflicts: Record<string, string[]> = {
  // "110110110": ["regest2", "regest3"],
  // "regest2": ["110110110"],
  // "10300057": ["some_other_id"] 
};
const LOAD_REGESTS_FALLBACK_ERROR = "__app_load_regests_failed__";
const REGESTS_PAGE_SIZE = 20;

interface MetadataItem {
  id: string;
  type: 'raw' | 'annotated' | 'ontology';
  version?: string | null;
  linked_annotations?: { version: string }[];
}

interface MetadataResponse {
  items: MetadataItem[];
  total: number;
  page: number;
  page_size: number;
  has_next: boolean;
}

type SortBy = 'id' | 'created_at' | 'version';
const isRegestType = (value: string | null): value is RegestType =>
  value === "raw" || value === "annotated" || value === "ontology";

const isSortBy = (value: string | null): value is SortBy =>
  value === "id" || value === "created_at" || value === "version";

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

const AppInner: React.FC = () => {
  const {isAuthenticated, fetchJSON, logout} = useAuth();
  const { t } = useTranslation();
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();

  const [regests, setRegests] = useState<IRegestaEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedRegesta, setSelectedRegesta] = useState<IRegestaEntry | null>(null);

  // Pagination state
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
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

  const updateUrlParams = useCallback(
    (updates: Record<string, string | null | undefined>) => {
      setSearchParams(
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
    [setSearchParams]
  );

  const dialogStateFromUrl = parseDialogState(searchParams.get("dialog"));
  const dialogNerReviewVersionFromUrl = searchParams.get("ner_version") || "";
  const dialogOntologyReviewVersionFromUrl = searchParams.get("ontology_version") || "";
  const hasRidInUrl = Boolean(searchParams.get("rid"));
  const showingProfileInApp = location.pathname === "/app/profile";

  const loadRegestsMetadata = useCallback( async (page: number = 1, append: boolean = false) => {
    try {
      if (page === 1) setLoading(true);
      else setLoadingMore(true);

      const url = apiUrl(
        `/api/regests/metadata?regest_type=${activeType}&sort_by=${activeSortBy}&page=${page}&page_size=${REGESTS_PAGE_SIZE}`
      );
      const data = await fetchJSON<MetadataResponse>(url);
  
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
            // Add version info if it exists
            ...(item.version && item.type === 'ontology' && {
              ontology: {
                version: item.version,
                explanation: loadingLabel,
                tbox: loadingLabel,
                abox: loadingLabel,
                annotation_versions: item.linked_annotations?.map(ann => ann.version) || []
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


      if (append) {
        setRegests(prev => [...prev, ...transformedRegests]);
      } else {
        setRegests(transformedRegests);
      }

      setCurrentPage(data.page);
      setHasNext(data.has_next);
      setTotalPages(Math.ceil(data.total / data.page_size));

    } catch (err) {
      setError(err instanceof Error ? err.message : LOAD_REGESTS_FALLBACK_ERROR);
      console.error('Error fetching regests metadata:', err);
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, [activeType, activeSortBy, fetchJSON, t]);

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

  const handleSelectRegesta = async (regestaEntry: IRegestaEntry, fromSearch: boolean = false) => {
    // Selecting a different regest should not keep an active workflow dialog from the previous one.
    updateUrlParams({
      dialog: null,
      ner_version: null,
      ontology_version: null,
    });

    if (fromSearch){
      setSelectedRegesta(regestaEntry);
      return;
    }
    
    const originalId = regestaEntry.id.split('_')[0];
    const regestType = regestaEntry.type;

    let version: string | undefined;
    if (regestType === 'ontology' && regestaEntry.regesta.ontology?.version)
      version = regestaEntry.regesta.ontology.version;
    else if (regestType === 'annotated' && regestaEntry.regesta.annotation_guideline_delta?.version)
      version = regestaEntry.regesta.annotation_guideline_delta.version;

    const apiURL = version
      ? apiUrl(`/api/regest/${originalId}/${version}?regest_type=${regestType}`)
      : apiUrl(`/api/regest/${originalId}?regest_type=${regestType}`)

    console.log(`Loading full regest data from: ${apiURL}`);
    try {
      const data = await fetchJSON<any>(apiURL);
      
      if (data.success) {
        const fullRegestaEntry: IRegestaEntry = {
          ...regestaEntry,
          regesta: {
            ...data.data,
            regest_type: data.type,
            competency_questions: data.data.competency_questions || []
          }
        };
        setSelectedRegesta(fullRegestaEntry);
      }
    } catch (err) {
      console.error('Error loading full regest data:', err);
      // Fallback to showing metadata-only entry
      setSelectedRegesta(regestaEntry);
    }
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
    isAuthenticated,
    fetchJSON,
    setActiveType,
    setSelectedRegesta,
    clearSelectionRestore: () => {
      restoredSelectionKeyRef.current = "";
    },
    updateUrlParams,
    mockConflicts,
  });

  useEffect(() => {
    const regestId = searchParams.get("rid");
    if (!regestId) {
      return;
    }

    const selectedTypeParam = searchParams.get("sel_type");
    const selectedType = isRegestType(selectedTypeParam)
      ? selectedTypeParam
      : selectedRegesta?.type || activeType;
    const version = searchParams.get("version") || "";
    const annotationVersion = searchParams.get("ann_version") || "";
    const selectionKey = `${regestId}|${selectedType}|${version}|${annotationVersion}`;

    if (restoredSelectionKeyRef.current === selectionKey) {
      return;
    }

    const restoreSelectedRegest = async () => {
      try {
        const apiURL =
          selectedType === "ontology" && version && annotationVersion
            ? apiUrl(`/api/regest/${regestId}/${version}/${annotationVersion}?regest_type=ontology`)
            : version
            ? apiUrl(`/api/regest/${regestId}/${version}?regest_type=${selectedType}`)
            : apiUrl(`/api/regest/${regestId}?regest_type=${selectedType}`);

        const data = await fetchJSON<any>(apiURL);
        if (!data.success) {
          return;
        }

        const restoredEntry: IRegestaEntry = {
          id: version ? `${regestId}_v${version}` : regestId,
          type: data.type as RegestType,
          regesta: {
            ...data.data,
            regest_type: data.type,
            competency_questions: data.data.competency_questions || [],
          },
          hasConflicts: !!mockConflicts[regestId],
        };

        restoredSelectionKeyRef.current = selectionKey;
        setSelectedRegesta(restoredEntry);
      } catch (err) {
        console.error("Error restoring selected regest from URL:", err);
      }
    };

    if (isAuthenticated) {
      restoreSelectedRegest();
    }
  }, [searchParams, activeType, selectedRegesta?.type, fetchJSON, isAuthenticated]);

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
    const selectedType = selectedRegesta.type;
    const version =
      selectedType === "ontology"
        ? selectedRegesta.regesta.ontology?.version
        : selectedType === "annotated"
        ? selectedRegesta.regesta.annotation_guideline_delta?.version
        : undefined;
    const annotationVersion =
      selectedType === "ontology"
        ? selectedRegesta.regesta.annotation_guideline_delta?.version
        : undefined;

    const selectionKey = `${originalId}|${selectedType}|${version || ""}|${annotationVersion || ""}`;
    restoredSelectionKeyRef.current = selectionKey;

    updateUrlParams({
      rid: originalId,
      sel_type: selectedType,
      version: version || null,
      ann_version: annotationVersion || null,
    });
  }, [selectedRegesta, hasRidInUrl, updateUrlParams]);

  useEffect(() => {
    if (!selectedRegesta || selectedRegesta.type !== activeType || selectedRegesta.id.includes("_ont_")) {
      return;
    }

    setRegests((previous) => {
      if (previous.some((entry) => entry.id === selectedRegesta.id)) {
        return previous;
      }
      return [selectedRegesta, ...previous];
    });
  }, [activeType, selectedRegesta]);

  const refreshCurrentRegest = useCallback(async () => {
    if (!selectedRegesta) return;
    
    const originalId = selectedRegesta.id.split('_')[0];
    const regestType = selectedRegesta.type;
    
    let version: string | undefined;
    if (regestType === 'ontology' && selectedRegesta.regesta.ontology?.version)
      version = selectedRegesta.regesta.ontology.version;
    else if (regestType === 'annotated' && selectedRegesta.regesta.annotation_guideline_delta?.version)
      version = selectedRegesta.regesta.annotation_guideline_delta.version;

    const apiURL = version
      ? apiUrl(`/api/regest/${originalId}/${version}?regest_type=${regestType}`)
      : apiUrl(`/api/regest/${originalId}?regest_type=${regestType}`)

    console.log(`Refreshing regest data from: ${apiURL}`);
    try {
      const data = await fetchJSON<any>(apiURL);
      
      if (data.success) {
        const refreshedEntry: IRegestaEntry = {
          ...selectedRegesta,
          regesta: {
            ...data.data,
            regest_type: data.type,
            competency_questions: data.data.competency_questions || []
          }
        };
        setSelectedRegesta(refreshedEntry);
      }
    } catch (err) {
      console.error('Error refreshing regest data:', err);
    }
  }, [selectedRegesta, fetchJSON]);

  // Refresh current regest and drawer
  const handleDataUpdate = useCallback(async () => {
    await Promise.all([
      refreshCurrentRegest(),
      //refreshDrawerList()
    ]);
  }, [refreshCurrentRegest]);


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
      onLoadMore={loadMoreRegests}
      hasMore={hasNext}
      loadingMore={loadingMore}
      currentPage={currentPage}
      totalPages={totalPages}
      activeType={activeType}
      activeSortBy={activeSortBy}
      onApplyFilters={applyFilter}
      onLogout={logout}
      onDataUpdate={handleDataUpdate}
    >
      {showingProfileInApp ? (
        <Profile embedded={true} backPath="/app" />
      ) : (
        <MainContent 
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
      <Route path="/app/*" element={<AppInner />} />
    </Routes>
  </AuthProvider>
);

export default App;

