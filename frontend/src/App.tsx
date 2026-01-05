import React, { useState, useEffect, useCallback } from "react";
import { IRegestaEntry, RegestType } from "./types/regestTypes";
import MainContent from "./components/MainContent";
import NavigationDrawer from "./components/Drawer";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import LoginForm from "./components/LoginForm";
import VerifyEmail from "./auth/Verify";
import ForgotPassword from "./auth/ForgotPassword";
import ResetPassword from "./auth/ResetPassword";
import { Routes, Route } from "react-router-dom";
import Profile from "./components/Profile";
import LandingPage from "./components/LandingPage";

const API_BASE = window.location.hostname === "localhost" ? "http://localhost:8000" : "";

const mockConflicts: Record<string, string[]> = {
  // "110110110": ["regest2", "regest3"],
  // "regest2": ["110110110"],
  // "10300057": ["some_other_id"] 
};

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

const AppInner: React.FC = () => {
  const {isAuthenticated, fetchJSON, logout} = useAuth();

  const [regests, setRegests] = useState<IRegestaEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedRegesta, setSelectedRegesta] = useState<IRegestaEntry | null>(null);

  // Pagination state
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  
  const [activeType, setActiveType] = useState<RegestType>("raw");
  const [activeSortBy, setActiveSortBy] = useState<'id' | 'created_at' | 'version' >("id")

  const loadRegestsMetadata = useCallback( async (page: number = 1, append: boolean = false) => {
    try {
      if (page === 1) setLoading(true);
      else setLoadingMore(true);

      const url = `${API_BASE}/api/regests/metadata?regest_type=${activeType}&sort_by=${activeSortBy}&page=${page}&page_size=50`;
      const data = await fetchJSON<MetadataResponse>(url);
  
      // Transform metadata into IRegestaEntry format
      const transformedRegests: IRegestaEntry[] = data.items.map((item) => {
        // unique key for each version
        const entryId = item.version ? `${item.id}_v${item.version}` : `${item.id}`;
        
        return {
          id: entryId,
          type: item.type as RegestType,
          regesta: {
            // Minimal data since content will be loaded on demand
            full_text: `Loading...`,
            header: { text: `Loading`, entities: [] },
            subentries: {},
            regest_type: item.type,
            // Add version info if it exists
            ...(item.version && item.type === 'ontology' && {
              ontology: {
                version: item.version,
                explanation: `Loading...`,
                tbox: `Loading...`,
                abox: `Loading...`,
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
      setError(err instanceof Error ? err.message : 'An error occurred');
      console.error('Error fetching regests metadata:', err);
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, [activeType, activeSortBy, fetchJSON]);

  useEffect(() => {
    if (isAuthenticated) {
      loadRegestsMetadata(1);
    }
  }, [activeType, activeSortBy, isAuthenticated, loadRegestsMetadata]);

  const loadMoreRegests = () => {
    if (hasNext && !loadingMore) {
      loadRegestsMetadata(currentPage + 1, true);
    }
  };

  const handleSelectRegesta = async (regestaEntry: IRegestaEntry, fromSearch: boolean = false) => {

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
      ? `${API_BASE}/api/regest/${originalId}/${version}?regest_type=${regestType}`
      : `${API_BASE}/api/regest/${originalId}?regest_type=${regestType}`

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
      ? `${API_BASE}/api/regest/${originalId}/${version}?regest_type=${regestType}`
      : `${API_BASE}/api/regest/${originalId}?regest_type=${regestType}`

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

  const refreshDrawerList = useCallback(async() => {
    await loadRegestsMetadata(1, false);
  }, [loadRegestsMetadata]);

  // Refresh current regest and drawer
  const handleDataUpdate = useCallback(async () => {
    await Promise.all([
      refreshCurrentRegest(),
      //refreshDrawerList()
    ]);
  }, [refreshCurrentRegest, refreshDrawerList]);


  const applyFilter = (filters: { type: RegestType; sortBy: 'id' | 'created_at' | 'version' }) => {
    setActiveType(filters.type);
    setActiveSortBy(filters.sortBy);
  };

  if (!isAuthenticated) {
    return <LoginForm />;
  }


  if (loading) {
    return <div className="flex h-screen items-center justify-center">
      <div className="text-lg text-gray-600">Loading regests...</div>
    </div>;
  }

  if (error) {
    return <div className="flex h-screen items-center justify-center">
      <div className="text-lg text-red-600">Error: {error}</div>
    </div>;
  }

  return (
    <NavigationDrawer 
      regestaList={regests}
      onSelectRegesta={handleSelectRegesta}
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
      <MainContent 
        regestaEntry={selectedRegesta}
        onDataUpdate={handleDataUpdate}
      />
    </NavigationDrawer>
  );
};

const App: React.FC = () => (
  <AuthProvider>
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginForm />} />
      <Route path="/verify" element={<VerifyEmail />} />
      <Route path="/forgot" element={<ForgotPassword />} />
      <Route path="/reset" element={<ResetPassword />} />
      <Route path="/profile" element={<Profile />} />
      <Route path="/app/*" element={<AppInner />} />
    </Routes>
  </AuthProvider>
);

export default App;