import { useCallback, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { ApiClient } from "../api/client";
import { ModelCatalogEntry, ModelCatalogResponse } from "../types/modelCatalog";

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
  setSelectedModel: Dispatch<SetStateAction<string>>;
  defaultModel: string;
  loading: boolean;
  error: string | null;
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

  const reload = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const response = await api.get<ModelCatalogResponse>(
        `/api/models/catalog?use_case=${encodeURIComponent(useCase)}`
      );
      const nextModels = Array.isArray(response?.models) ? response.models : [];
      const requestedDefault = String(
        response?.default_model || fallbackDefaultModel
      ).trim();

      setModels(nextModels);
      setDefaultModel(requestedDefault);

      if (nextModels.length === 0) {
        setSelectedModel("");
        setError(noModelsError);
        return;
      }

      setSelectedModel((previousValue) => {
        if (nextModels.some((item) => item.input_name === previousValue)) {
          return previousValue;
        }
        if (nextModels.some((item) => item.input_name === requestedDefault)) {
          return requestedDefault;
        }
        return nextModels[0].input_name;
      });
    } catch (err) {
      setModels([]);
      setSelectedModel("");
      setDefaultModel("");
      setError(err instanceof Error ? err.message : loadFailedError);
    } finally {
      setLoading(false);
    }
  }, [api, fallbackDefaultModel, loadFailedError, noModelsError, useCase]);

  return {
    models,
    selectedModel,
    setSelectedModel,
    defaultModel,
    loading,
    error,
    reload,
  };
}
