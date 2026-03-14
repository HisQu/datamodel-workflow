import { type Dispatch, type SetStateAction, useCallback, useEffect, useRef, useState } from "react";
import { apiUrl } from "../config/api";
import { IRegestaEntry, RegestType } from "../types/regestTypes";

interface GlobalNeighborsResponse {
  success?: boolean;
  id?: string;
  previous_id?: string | null;
  next_id?: string | null;
}

interface UseGlobalRegestNavigationOptions {
  activeType: RegestType;
  selectedRegesta: IRegestaEntry | null;
  isAuthenticated: boolean;
  fetchJSON: <T = any>(url: string, init?: RequestInit) => Promise<T>;
  setActiveType: Dispatch<SetStateAction<RegestType>>;
  setSelectedRegesta: Dispatch<SetStateAction<IRegestaEntry | null>>;
  clearSelectionRestore: () => void;
  updateUrlParams: (updates: Record<string, string | null | undefined>) => void;
  mockConflicts: Record<string, string[]>;
}

interface UseGlobalRegestNavigationResult {
  hasPreviousRegest: boolean;
  hasNextRegest: boolean;
  navigationBusy: boolean;
  selectRandomRegest: () => Promise<void>;
  selectPreviousRegest: () => Promise<void>;
  selectNextRegest: () => Promise<void>;
}

const isRegestType = (value: unknown): value is RegestType =>
  value === "raw" || value === "annotated" || value === "ontology";

export function useGlobalRegestNavigation({
  activeType,
  selectedRegesta,
  isAuthenticated,
  fetchJSON,
  setActiveType,
  setSelectedRegesta,
  clearSelectionRestore,
  updateUrlParams,
  mockConflicts,
}: UseGlobalRegestNavigationOptions): UseGlobalRegestNavigationResult {
  const [neighbors, setNeighbors] = useState<{ previousId: string | null; nextId: string | null }>({
    previousId: null,
    nextId: null,
  });
  const [navigationBusy, setNavigationBusy] = useState(false);
  const latestRegestCacheRef = useRef<Map<string, IRegestaEntry>>(new Map());

  const loadGlobalLatestRegestById = useCallback(
    async (regestId: string): Promise<IRegestaEntry> => {
      const cached = latestRegestCacheRef.current.get(regestId);
      if (cached) {
        return cached;
      }

      const data = await fetchJSON<any>(apiUrl(`/api/regest/${regestId}`));
      if (!data?.success || !data?.data) {
        throw new Error(data?.error || data?.message || `Failed to load regest ${regestId}.`);
      }

      const resolvedType: RegestType = isRegestType(data.type) ? data.type : "raw";
      const version =
        resolvedType === "ontology"
          ? data.data.ontology?.version
          : resolvedType === "annotated"
          ? data.data.annotation_guideline_delta?.version
          : undefined;

      const fullEntry: IRegestaEntry = {
        id: version ? `${regestId}_v${version}` : regestId,
        type: resolvedType,
        regesta: {
          ...data.data,
          regest_type: resolvedType,
          competency_questions: data.data.competency_questions || [],
        },
        hasConflicts: !!mockConflicts[regestId],
      };

      latestRegestCacheRef.current.set(regestId, fullEntry);
      return fullEntry;
    },
    [fetchJSON, mockConflicts]
  );

  const prefetchGlobalLatestRegest = useCallback(
    (regestId?: string | null) => {
      if (!regestId || latestRegestCacheRef.current.has(regestId)) {
        return;
      }
      void loadGlobalLatestRegestById(regestId).catch(() => undefined);
    },
    [loadGlobalLatestRegestById]
  );

  const selectGlobalRegestById = useCallback(
    async (regestId: string) => {
      updateUrlParams({
        dialog: null,
        ner_version: null,
        ontology_version: null,
      });

      clearSelectionRestore();
      const selected = await loadGlobalLatestRegestById(regestId);

      if (selected.type !== activeType) {
        setActiveType(selected.type);
      }
      setSelectedRegesta(selected);
    },
    [
      activeType,
      clearSelectionRestore,
      loadGlobalLatestRegestById,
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
          apiUrl(`/api/regests/neighbors/${currentId}`)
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
  }, [fetchJSON, isAuthenticated, prefetchGlobalLatestRegest, selectedRegesta]);

  const selectRandomRegest = useCallback(async () => {
    const response = await fetchJSON<any>(apiUrl("/api/regests/random"));
    if (!response?.success || !response?.id) {
      throw new Error(response?.error || response?.message || "Random regest selection failed.");
    }
    await selectGlobalRegestById(String(response.id));
  }, [fetchJSON, selectGlobalRegestById]);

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
