import { useCallback, useEffect, useRef, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { ApiClient } from "../api/client";
import { ModelCatalogEntry, ModelCatalogResponse, modelOptionKey } from "../types/modelCatalog";

export type ModelUseCase = "ner" | "ontology" | "general";

interface UseModelCatalogOptions {
  api: ApiClient;
  useCase: ModelUseCase;
  noModelsError: string;
  loadFailedError: string;
  fallbackDefaultModel?: string;
}

interface UseModelCatalogResult {
  models: ModelCatalogEntry[];
  selectedModel: string;
  selectedEntry: ModelCatalogEntry | null;
  setSelectedModel: Dispatch<SetStateAction<string>>;
  defaultModel: string;
  loading: boolean;
  error: string | null;
  unavailableProviders: string[];
  reload: () => Promise<void>;
}

export function useModelCatalog({
  api,
  useCase,
  noModelsError,
  loadFailedError,
  fallbackDefaultModel = "",
}: UseModelCatalogOptions): UseModelCatalogResult {
  const [models, setModels] = useState<ModelCatalogEntry[]>([]);
  const [selectedModel, setSelectedModel] = useState("");
  const [defaultModel, setDefaultModel] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unavailableProviders, setUnavailableProviders] = useState<string[]>([]);
  const noModelsErrorRef = useRef(noModelsError);
  const loadFailedErrorRef = useRef(loadFailedError);

  useEffect(() => {
    noModelsErrorRef.current = noModelsError;
  }, [noModelsError]);

  useEffect(() => {
    loadFailedErrorRef.current = loadFailedError;
  }, [loadFailedError]);

  const reload = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      setUnavailableProviders([]);

      const response = await api.get<ModelCatalogResponse>(
        `/api/models/catalog?use_case=${encodeURIComponent(useCase)}`
      );
      const nextModels = Array.isArray(response?.models) ? response.models : [];
      const requestedDefault = String(
        response?.default_model || fallbackDefaultModel
      ).trim();
      const requestedProvider = String(response?.default_provider || "").trim();

      setModels(nextModels);
      setDefaultModel(requestedDefault);

      if (nextModels.length === 0) {
        setError(noModelsErrorRef.current);
        return;
      }

      setUnavailableProviders(Object.entries(response?.provider_status ?? {})
        .filter(([, state]) => state?.status === "unavailable")
        .map(([provider]) => provider));

      setSelectedModel((previousValue) => {
        if (nextModels.some((item) => modelOptionKey(item) === previousValue)) {
          return previousValue;
        }
        const defaultEntry = nextModels.find((item) =>
          item.provider_model_id === requestedDefault &&
          item.provider === requestedProvider
        );
        if (defaultEntry) {
          return modelOptionKey(defaultEntry);
        }
        const testEntry = nextModels.find((item) =>
          item.provider === "test" && item.provider_model_id === "test"
        );
        return testEntry ? modelOptionKey(testEntry) : "";
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : loadFailedErrorRef.current);
    } finally {
      setLoading(false);
    }
  }, [api, fallbackDefaultModel, useCase]);

  return {
    models,
    selectedModel,
    selectedEntry: models.find((item) => modelOptionKey(item) === selectedModel) ?? null,
    setSelectedModel,
    defaultModel,
    loading,
    error,
    unavailableProviders,
    reload,
  };
}
