import { type Dispatch, type SetStateAction, useCallback, useEffect, useState } from "react";
import { apiUrl } from "../config/api";
import { withBranchQuery } from "../ontologyBranch/branchUrls";
import { IRegestaEntry, RegestType, RegestTypeFilter } from "../types/regestTypes";

interface GlobalNeighborsResponse {
  success?: boolean;
  id?: string;
  previous_id?: string | null;
  next_id?: string | null;
}

interface UseGlobalRegestNavigationOptions {
  activeType: RegestTypeFilter;
  selectedRegesta: IRegestaEntry | null;
  isAuthenticated: boolean;
  fetchJSON: <T = any>(url: string, init?: RequestInit) => Promise<T>;
  loadLatestRegestById: (regestId: string) => Promise<IRegestaEntry | null>;
  prefetchLatestRegestById: (regestId: string) => void;
  setActiveType: Dispatch<SetStateAction<RegestTypeFilter>>;
  setSelectedRegesta: Dispatch<SetStateAction<IRegestaEntry | null>>;
  clearSelectionRestore: () => void;
  updateUrlParams: (updates: Record<string, string | null | undefined>) => void;
  branch: string;
}

interface UseGlobalRegestNavigationResult {
  hasPreviousRegest: boolean;
  hasNextRegest: boolean;
  navigationBusy: boolean;
  selectRandomRegest: () => Promise<void>;
  selectPreviousRegest: () => Promise<void>;
  selectNextRegest: () => Promise<void>;
}

export function useGlobalRegestNavigation({
  activeType,
  selectedRegesta,
  isAuthenticated,
  fetchJSON,
  loadLatestRegestById,
  prefetchLatestRegestById,
  setActiveType,
  setSelectedRegesta,
  clearSelectionRestore,
  updateUrlParams,
  branch,
}: UseGlobalRegestNavigationOptions): UseGlobalRegestNavigationResult {
  const [neighbors, setNeighbors] = useState<{ previousId: string | null; nextId: string | null }>({
    previousId: null,
    nextId: null,
  });
  const [navigationBusy, setNavigationBusy] = useState(false);

  const prefetchGlobalLatestRegest = useCallback(
    (regestId?: string | null) => {
      if (!regestId) {
        return;
      }
      prefetchLatestRegestById(regestId);
    },
    [prefetchLatestRegestById]
  );

  const selectGlobalRegestById = useCallback(
    async (regestId: string) => {
      updateUrlParams({
        dialog: null,
        ner_version: null,
        ontology_version: null,
      });

      clearSelectionRestore();
      const selected = await loadLatestRegestById(regestId);
      if (!selected) {
        return;
      }

      if (activeType !== "all" && selected.type !== activeType) {
        setActiveType(selected.type);
      }
      setSelectedRegesta(selected);
    },
    [
      activeType,
      clearSelectionRestore,
      loadLatestRegestById,
      setActiveType,
      setSelectedRegesta,
      updateUrlParams,
    ]
  );

  useEffect(() => {
    if (!isAuthenticated || !selectedRegesta) {
      setNeighbors({ previousId: null, nextId: null });
      return;
    }

    const currentId = selectedRegesta.id.split("_")[0];
    let cancelled = false;

    const loadNeighbors = async () => {
      try {
        const response = await fetchJSON<GlobalNeighborsResponse>(
          apiUrl(withBranchQuery(`/api/regests/neighbors/${currentId}`, branch))
        );
        if (cancelled || !response?.success) {
          return;
        }

        const previousId = response.previous_id || null;
        const nextId = response.next_id || null;
        setNeighbors({ previousId, nextId });
        prefetchGlobalLatestRegest(previousId);
        prefetchGlobalLatestRegest(nextId);
      } catch {
        if (!cancelled) {
          setNeighbors({ previousId: null, nextId: null });
        }
      }
    };

    void loadNeighbors();
    return () => {
      cancelled = true;
    };
  }, [branch, fetchJSON, isAuthenticated, prefetchGlobalLatestRegest, selectedRegesta]);

  const selectRandomRegest = useCallback(async () => {
    const response = await fetchJSON<any>(
      apiUrl(withBranchQuery("/api/regests/random", branch))
    );
    if (!response?.success || !response?.id) {
      throw new Error(response?.error || response?.message || "Random regest selection failed.");
    }
    await selectGlobalRegestById(String(response.id));
  }, [branch, fetchJSON, selectGlobalRegestById]);

  const selectPreviousRegest = useCallback(async () => {
    if (!neighbors.previousId || navigationBusy) {
      return;
    }
    setNavigationBusy(true);
    try {
      await selectGlobalRegestById(neighbors.previousId);
    } finally {
      setNavigationBusy(false);
    }
  }, [neighbors.previousId, navigationBusy, selectGlobalRegestById]);

  const selectNextRegest = useCallback(async () => {
    if (!neighbors.nextId || navigationBusy) {
      return;
    }
    setNavigationBusy(true);
    try {
      await selectGlobalRegestById(neighbors.nextId);
    } finally {
      setNavigationBusy(false);
    }
  }, [neighbors.nextId, navigationBusy, selectGlobalRegestById]);

  return {
    hasPreviousRegest: Boolean(neighbors.previousId),
    hasNextRegest: Boolean(neighbors.nextId),
    navigationBusy,
    selectRandomRegest,
    selectPreviousRegest,
    selectNextRegest,
  };
}
