import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { apiUrl } from "../config/api";

const STORAGE_KEY = "ontologyBranch";
export const DEFAULT_ONTOLOGY_BRANCH = "main";

export interface OntologyBranch {
  branch_slug: string;
  branch_name: string;
  github_branch: string;
  annotation_collection: string;
  ontology_collection: string;
  latest_version: string;
  status: string;
  creator_id?: string | null;
  created_at?: string;
  updated_at?: string;
}

interface BranchesResponse {
  success?: boolean;
  branches?: OntologyBranch[];
  message?: string;
  error?: string;
}

interface OntologyBranchContextValue {
  branches: OntologyBranch[];
  activeBranch: string;
  activeBranchInfo: OntologyBranch | null;
  loading: boolean;
  error: string | null;
  setActiveBranch: (branch: string) => void;
  refreshBranches: () => Promise<void>;
}

const OntologyBranchContext = createContext<OntologyBranchContextValue | undefined>(
  undefined
);

function normalizeBranchSlug(value: string | null | undefined): string {
  const normalized = String(value || "").trim().toLowerCase();
  return normalized || DEFAULT_ONTOLOGY_BRANCH;
}

function getInitialBranch(searchParams: URLSearchParams): string {
  const branchFromUrl = normalizeBranchSlug(searchParams.get("branch"));
  if (branchFromUrl !== DEFAULT_ONTOLOGY_BRANCH) {
    return branchFromUrl;
  }
  try {
    return normalizeBranchSlug(window.localStorage.getItem(STORAGE_KEY));
  } catch {
    return DEFAULT_ONTOLOGY_BRANCH;
  }
}

export function OntologyBranchProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const { isAuthenticated, fetchJSON } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [branches, setBranches] = useState<OntologyBranch[]>([]);
  const [activeBranch, setActiveBranchState] = useState(() =>
    getInitialBranch(searchParams)
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const autoRefreshAuthStateRef = useRef<boolean | null>(null);

  const persistActiveBranch = useCallback(
    (branch: string) => {
      const normalized = normalizeBranchSlug(branch);
      setActiveBranchState(normalized);
      try {
        window.localStorage.setItem(STORAGE_KEY, normalized);
      } catch {
        // Storage is optional; URL/state still carry the active branch.
      }
      setSearchParams(
        (previous) => {
          const next = new URLSearchParams(previous);
          if (normalized === DEFAULT_ONTOLOGY_BRANCH) {
            next.delete("branch");
          } else {
            next.set("branch", normalized);
          }
          return next;
        },
        { replace: true }
      );
    },
    [setSearchParams]
  );

  const refreshBranches = useCallback(async () => {
    if (!isAuthenticated) {
      setBranches([]);
      return;
    }
    try {
      setLoading(true);
      setError(null);
      const response = await fetchJSON<BranchesResponse>(
        apiUrl("/api/github_ontology/branches")
      );
      if (!response?.success || !Array.isArray(response.branches)) {
        throw new Error(
          response?.error || response?.message || "Failed to load branches."
        );
      }

      const nextBranches = response.branches;
      setBranches(nextBranches);
      const available = new Set(
        nextBranches.map((branch) => branch.branch_slug)
      );
      if (!available.has(activeBranch)) {
        persistActiveBranch(
          available.has(DEFAULT_ONTOLOGY_BRANCH)
            ? DEFAULT_ONTOLOGY_BRANCH
            : nextBranches[0]?.branch_slug || DEFAULT_ONTOLOGY_BRANCH
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load branches.");
    } finally {
      setLoading(false);
    }
  }, [activeBranch, fetchJSON, isAuthenticated, persistActiveBranch]);

  useEffect(() => {
    if (autoRefreshAuthStateRef.current === isAuthenticated) {
      return;
    }
    autoRefreshAuthStateRef.current = isAuthenticated;
    void refreshBranches();
  }, [isAuthenticated, refreshBranches]);

  useEffect(() => {
    const branchFromUrl = searchParams.get("branch");
    if (!branchFromUrl) {
      return;
    }
    const normalized = normalizeBranchSlug(branchFromUrl);
    if (normalized !== activeBranch) {
      persistActiveBranch(normalized);
    }
  }, [activeBranch, persistActiveBranch, searchParams]);

  const activeBranchInfo = useMemo(
    () =>
      branches.find((branch) => branch.branch_slug === activeBranch) || null,
    [activeBranch, branches]
  );

  const value = useMemo<OntologyBranchContextValue>(
    () => ({
      branches,
      activeBranch,
      activeBranchInfo,
      loading,
      error,
      setActiveBranch: persistActiveBranch,
      refreshBranches,
    }),
    [
      activeBranch,
      activeBranchInfo,
      branches,
      error,
      loading,
      persistActiveBranch,
      refreshBranches,
    ]
  );

  return (
    <OntologyBranchContext.Provider value={value}>
      {children}
    </OntologyBranchContext.Provider>
  );
}

export function useOntologyBranch(): OntologyBranchContextValue {
  const context = useContext(OntologyBranchContext);
  if (!context) {
    throw new Error("useOntologyBranch must be used inside OntologyBranchProvider");
  }
  return context;
}
